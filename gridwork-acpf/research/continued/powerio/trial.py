"""Read identical literal sources with two routes on the same archived package version."""
import base64
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import sys
import tempfile
import zlib

import pandapower as pp
import powerio

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "aggregate"))
from experiment import LOADS, ORDERS, case_bytes, case_name, literal_case, native, oracle


def powerio_result(file, enforce):
    parsed = powerio.parse(str(file))
    encoded = powerio.serialize(parsed)
    restored = powerio.deserialize(encoded.artifacts[0].data)
    output = powerio.emit(restored, "pandapower-json")
    net = pp.from_json_string(output.text)
    bus = int(output.id_map["bus"]["2"]["index"])
    slack = int(output.id_map["bus"]["1"]["index"])
    line = output.id_map["branch"]["1-2"]
    if line["table"] != "line":
        raise ValueError("unexpected branch type")
    idx = int(line["index"])
    pair = ("to","from") if line.get("flip") else ("from","to")
    if [int(net.line.at[idx,s+"_bus"]) for s in pair] != [slack,bus]:
        raise ValueError("branch identity mismatch")
    pp.runpp(net, algorithm="nr", init="flat", calculate_voltage_angles=True, enforce_q_lims=enforce,
             trafo_model="pi", tolerance_mva=1e-10, max_iteration=50, numba=False, lightsim2grid=False)
    if not net.converged:
        raise RuntimeError("failed to converge")
    powers, reactive, roles = {}, {}, {}
    for family in ("gen","sgen"):
        for i, unit in net[family].iterrows():
            if unit.bus != bus or not unit.in_service:
                continue
            label = {15.:"A",25.:"B"}.get(float(unit.p_mw))
            if label is None or label in roles:
                raise ValueError("source machine identity ambiguous")
            record = net["res_"+family].loc[i]
            roles[label] = family
            powers[label], reactive[label] = float(record.p_mw), float(record.q_mvar)
    if set(roles) != {"A","B"}:
        raise ValueError("source machine unavailable")
    return {"vm_pu":float(net.res_bus.at[bus,"vm_pu"]), "va_deg":float(net.res_bus.at[bus,"va_degree"]),
            "terminal":[float(net.res_line.at[idx,q+"_"+side+"_"+unit]) for side in pair
                        for q,unit in (("p","mw"),("q","mvar"))],
            "p_by_unit":powers,"q_by_unit":reactive,"total_q":sum(reactive.values()), "roles":roles}


def run(folder):
    rows=[]
    for load in LOADS:
        for order in ORDERS:
            name=case_name(load,order)
            data=case_bytes(load,order)
            file=folder/(name+".m")
            file.write_bytes(data)
            for limits in (False,True):
                for route in ("direct","powerio"):
                    r={"name":name,"case_sha256":hashlib.sha256(file.read_bytes()).hexdigest(),"load":load,
                       "order":order,"limits":limits,"arm":route,"expected":oracle(load,limits)}
                    try:
                        if route=="powerio":
                            r["actual"]=powerio_result(file,limits)
                        else:
                            r["actual"]=native(literal_case(data),order,limits,"stock")
                        json.dumps(r["actual"],allow_nan=False)
                        r["status"]="solved"
                    except Exception as exc:
                        r.pop("actual",None)
                        r.update(status="unavailable",reason=type(exc).__name__+": "+str(exc))
                    rows.append(r)
    return {"run":os.environ["GITHUB_RUN_ID"],"commit":os.environ["GITHUB_SHA"],
            "versions":{k:metadata.version(k) for k in ("powerio","pandapower","numpy","scipy")},"rows":rows}


if __name__=="__main__":
    target=Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as d:
        data=(json.dumps(run(Path(d)),indent=2,allow_nan=False)+"\n").encode()
    target.write_bytes(data)
    print("ROUTE_DATA "+base64.b64encode(zlib.compress(data,9)).decode())
