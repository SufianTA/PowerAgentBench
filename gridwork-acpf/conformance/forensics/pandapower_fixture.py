"""Execute pandapower's installed converter, Newton solver and native element reporting."""
import argparse
import hashlib
from importlib import metadata
import inspect
import json
from pathlib import Path
import sys

import numpy as np
import pandapower as pp
from pandapower.converter.pypower.from_ppc import from_ppc

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from grade import compare


def native_run(case,taps,kv,oracle):
    ppc = {**case, **{key:np.array(case[key],dtype=float) for key in ("bus","gen","branch")}}
    ppc["branch"][:,8] = taps
    ppc["bus"][1,9] = kv
    # Original fixture has a source-column zero/one pair, no fixed phase shift.
    # Changing only the bus voltage-base metadata leaves its per-unit PPC
    # equations unchanged. The converter may select a different element type.
    net = from_ppc(ppc,f_hz=60,validate_conversion=False)
    pp.runpp(net,algorithm="nr",calculate_voltage_angles=True,init="flat",numba=False,
             lightsim2grid=False,enforce_q_lims=False,max_iteration=50,tolerance_mva=1e-9)
    if not net.converged:
        raise RuntimeError("pandapower did not converge")
    labels = [int(b[0]) for b in case["bus"]]
    native_bus = {str(i):net.res_bus.loc[i,["vm_pu","va_degree","p_mw","q_mvar"]].to_dict() for i in labels}
    gen = [[0.,0.] for i in labels]
    slack = []
    for i,g in net.ext_grid.iterrows():
        pair = net.res_ext_grid.loc[i,["p_mw","q_mvar"]].tolist()
        gen[labels.index(int(g.bus))] = pair
        slack.append({"bus":int(g.bus),"p_mw":pair[0],"q_mvar":pair[1]})
    branches, sf, st = [],[],[]
    lookup = net._from_ppc_lookups["branch"]
    for original in range(len(taps)):
        kind,idx = lookup.at[original,"element_type"],int(lookup.at[original,"element"])
        if kind not in ("line","impedance"):
            raise ValueError(f"Unexpected converter element type {kind}")
        element = net[kind].loc[idx]
        row = net["res_"+kind].loc[idx,["p_from_mw","q_from_mvar","p_to_mw","q_to_mvar"]]
        if [int(element.from_bus),int(element.to_bus)] != ppc["branch"][original,:2].astype(int).tolist():
            raise ValueError("Native orientation differs from input")
        params = ("length_km","c_nf_per_km") if kind=="line" else ("bf_pu","bt_pu","sn_mva")
        branches.append({"source_row":original,"tap":taps[original],"element_type":kind,
                         "element":idx,"native_parameters":{k:float(element[k]) for k in params},
                         "native_result":row.to_dict()})
        sf.append(row.iloc[:2].tolist())
        st.append(row.iloc[2:].tolist())
    candidate = {"converged":True,"bus_ids":labels,"vm_pu":[native_bus[str(i)]["vm_pu"] for i in labels],
                 "va_deg":[native_bus[str(i)]["va_degree"] for i in labels],"generation_by_bus_mva":gen,
                 "branch_from_mva":sf,"branch_to_mva":st}
    identity = {"angle_shift_deg":0,"bus_map":dict(zip(labels,labels)),"branch_targets":[[0],[1]]}
    return {"source_taps":taps,"bus_base_kv":[case["bus"][0][9],kv],"converged":True,
            "native_bus":native_bus,"native_branch":branches,"native_ext_grid":slack,
            "normalized_result":candidate,"analytic_grade":compare(oracle,candidate,identity,case["baseMVA"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("pandapower-native.json"))
    args = parser.parse_args()
    case_path = HERE/"unity-tap-case.json"
    case = json.loads(case_path.read_text())
    oracle = json.loads((HERE/"unity-tap-expected.json").read_text())
    converter_path = Path(inspect.getfile(from_ppc))
    runs = [native_run(case,taps,kv,oracle) for kv in (230.,138.) for taps in ([0,1],[1,0],[0,0],[1,1])]
    result = {"schema":"gridwork-pandapower-fixture-v1","fixture_sha256":hashlib.sha256(case_path.read_bytes()).hexdigest(),
              "converter":"pandapower.converter.pypower.from_ppc","native_solver":"pandapower.runpp(nr)",
              "converter_module_sha256":hashlib.sha256(converter_path.read_bytes()).hexdigest(),
              "versions":{k:metadata.version(k) for k in ("pandapower","numpy","scipy","pandas")},
              "f_hz":60,"solver_tolerance_mva":1e-9,"runs":runs}
    args.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    for row in runs:
        print("NATIVE_RUN="+json.dumps(row,separators=(",",":"),allow_nan=False))
    print("NATIVE_ENV="+json.dumps({k:v for k,v in result.items() if k!="runs"},separators=(",",":")))
    # A genuine adapter discrepancy is an experiment outcome; malformed or
    # incomplete results, missing circuits or an unconverged run raise above.
    assert len(runs)==8 and all(len(r["native_branch"])==2 and "worst" in r["analytic_grade"] for r in runs)


if __name__=="__main__":
    main()
