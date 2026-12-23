"""PowerIO 0.12.5 public MATPOWER reader/IR/pandapower JSON writer, then native pandapower."""
from copy import deepcopy
import hashlib
import json
from importlib import metadata
from pathlib import Path
import sys
import tempfile

import pandapower as pp
import powerio

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from grade import compare


def mfile(case):
    data = ["function mpc = fixture", "mpc.version = '2';", "mpc.baseMVA = 100;"]
    for name in ("bus","gen","branch"):
        rows = [" ".join(format(v,".17g") for v in row)+";" for row in case[name]]
        data.append("mpc."+name+" = [\n"+"\n".join(rows)+"\n];")
    return "\n".join(data)+"\n"


def convert(case):
    source = mfile(case)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"fixture.m"
        path.write_text(source)
        module = powerio.parse(str(path))
        snapshot = powerio.serialize(module)
        restored = powerio.deserialize(snapshot.artifacts[0].data)
        emitted = powerio.emit(restored,"pandapower-json")
        info = {"source_sha256":hashlib.sha256(source.encode()).hexdigest(),
                "json_sha256":hashlib.sha256(emitted.text.encode()).hexdigest(),"id_map":emitted.id_map,
                "diagnostics":powerio.diagnostic_records(emitted.diagnostics)}
        net = pp.from_json_string(emitted.text)
        return net, info


def locate(record):
    return int(record.get("key",record["index"]))


def run(original,oracle,taps):
    case = deepcopy(original)
    for row, tap in zip(case["branch"],taps):
        row[8] = tap
    net, info = convert(case)
    pp.runpp(net,algorithm="nr",calculate_voltage_angles=True,init="flat",numba=False,
             lightsim2grid=False,enforce_q_lims=False,max_iteration=50,tolerance_mva=1e-9)
    if not net.converged:
        raise RuntimeError("Native solver did not converge")
    ids = info["id_map"]
    labels = [int(row[0]) for row in case["bus"]]
    native_bus_ids = [locate(ids["bus"][str(i)]) for i in labels]
    out = {"converged":True,"bus_ids":labels,"vm_pu":[],"va_deg":[],
           "generation_by_bus_mva":[[0.,0.] for _ in labels],"branch_from_mva":[],"branch_to_mva":[]}
    for idx in native_bus_ids:
        out["vm_pu"].append(float(net.res_bus.loc[idx,"vm_pu"]))
        out["va_deg"].append(float(net.res_bus.loc[idx,"va_degree"]))
    for table in ("gen","ext_grid","sgen"):
        for idx,row in net[table].iterrows():
            if row.in_service:
                pair = net["res_"+table].loc[idx,["p_mw","q_mvar"]].tolist()
                i = native_bus_ids.index(int(row.bus))
                out["generation_by_bus_mva"][i][0] += pair[0]
                out["generation_by_bus_mva"][i][1] += pair[1]
    native_branch = []
    for key in ("1-2","1-2-2"):
        record = ids["branch"][key]
        kind,idx = record["table"],locate(record)
        if kind == "line":
            a,b = "from","to"
        elif kind == "trafo":
            a,b = "hv","lv"
        else:
            raise ValueError(f"Unexpected exported element {kind}")
        if record.get("flip",False):
            a,b = b,a
        f = net["res_"+kind].loc[idx,["p_"+a+"_mw","q_"+a+"_mvar"]].tolist()
        t = net["res_"+kind].loc[idx,["p_"+b+"_mw","q_"+b+"_mvar"]].tolist()
        out["branch_from_mva"].append(f)
        out["branch_to_mva"].append(t)
        native_branch.append({"source_uid":key,"kind":kind,"native_index":idx,"from_mw_mvar":f,"to_mw_mvar":t})
    shunts = [{"index":int(i),"bus":int(row.bus),"name":str(row["name"]),"nominal_mvar":float(row.q_mvar),
               "solved_mw_mvar":net.res_shunt.loc[i,["p_mw","q_mvar"]].tolist()}
              for i,row in net.shunt.iterrows()]
    identity = {"angle_shift_deg":0,"bus_map":dict(zip(labels,labels)),"branch_targets":[[0],[1]]}
    raw = compare(oracle,out,identity,100.)
    gauge = {**identity,"angle_shift_deg":out["va_deg"][0]-oracle["va_deg"][0]}
    adjusted = deepcopy(out)
    # Assignment is identifiable on this fixture only: no original bus shunts
    # and at most one transformed source branch, at two distinct endpoint buses.
    trafo = [i for i,b in enumerate(native_branch) if b["kind"]=="trafo"]
    if shunts:
        if len(trafo)!=1 or len(shunts)!=2 or {s["bus"] for s in shunts}!=set(native_bus_ids):
            raise ValueError("Fixture does not allow unambiguous auxiliary-shunt ownership")
        for sh in shunts:
            if sh["name"] != "trafo charging":
                raise ValueError("Unexpected auxiliary shunt type")
            terminal = "branch_from_mva" if sh["bus"] == native_bus_ids[0] else "branch_to_mva"
            for k in range(2):
                adjusted[terminal][trafo[0]][k] += sh["solved_mw_mvar"][k]
    return {"source_taps":taps,"native_branches":native_branch,"native_shunts":shunts,
            "native_result":out,"raw_grade":raw,"gauge_only_grade":compare(oracle,out,gauge,100.),
            "absolute_slack_shift_deg":gauge["angle_shift_deg"],
            "reassembled_result":adjusted,"reassembled_gauge_aligned_grade":compare(oracle,adjusted,gauge,100.),
            "converter":info}


if __name__=="__main__":
    case = json.loads((HERE/"unity-tap-case.json").read_text())
    oracle = json.loads((HERE/"unity-tap-expected.json").read_text())
    output = {"schema":"powerio-pandapower-fixture-v1","versions":{k:metadata.version(k) for k in
              ("powerio","pandapower","numpy","scipy","pandas")},"runs":[]}
    for taps in ([0,1],[1,0],[0,0]):
        row = run(case,oracle,taps)
        output["runs"].append(row)
        print("BRIDGE_RECORD="+json.dumps(row,separators=(",",":"),allow_nan=False),flush=True)
    print("BRIDGE_ENV="+json.dumps(output["versions"],separators=(",",":")))
    Path("powerio-pandapower.json").write_text(json.dumps(output,indent=2,allow_nan=False)+"\n")
