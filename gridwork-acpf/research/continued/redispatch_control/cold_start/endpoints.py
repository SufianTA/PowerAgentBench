"""Recompute initialized and solved differences from full source-coordinate arrays."""
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from verify import compare
from witness import validate


def angle_diff(a,b):
    return abs((a-b+180)%360-180)


def initialization(case, record):
    buses = case["bus"]
    if not record["stages"]:
        return {"observed":False}
    st = record["stages"][0]
    assert len(st["vm"]) == len(st["va"]) == len(buses)
    out = {"observed":True, "pq_vm_error_pu":0.0,
           "control_vm_error_pu":0.0, "angle_error_deg":0.0}
    for row, vm, va in zip(buses, st["vm"], st["va"], strict=True):
        i, kind = int(row[0]), int(row[1])
        if kind in (2,3):
            vg, = {g[5] for g in case["gen"] if int(g[0])==i and g[7]>0}
            out["control_vm_error_pu"] = max(out["control_vm_error_pu"],abs(vm-vg))
        else:
            assert kind == 1
            out["pq_vm_error_pu"] = max(out["pq_vm_error_pu"],abs(vm-row[7]))
        out["angle_error_deg"] = max(out["angle_error_deg"],angle_diff(va,row[8]))
    out["matches"] = max(out[k] for k in ("pq_vm_error_pu","control_vm_error_pu","angle_error_deg")) <= 1e-10
    return out


def summarize(d):
    inputs, records = d["inputs"], d["attempts"]
    idx = {(r["cold"],r["reverse"],r["limits"],r["arm"]):r for r in records}
    prior = {(r["reverse"],r["limits"],r["arm"]):r for r in d["archived_warm"]}
    assert len(idx) == len(records) == 24 and len(prior)==12
    canonical = inputs["0-0"]["case"]
    buses = canonical["bus"]
    refpos, = [i for i,r in enumerate(buses) if r[1]==3]
    ref, base = int(buses[refpos][0]), canonical["baseMVA"]
    out={"input_contrasts":[], "runs":[], "comparisons":[]}
    for rev in (0,1):
        warm, cold = [inputs[f"{mode}-{rev}"] for mode in (0,1)]
        assert warm["source_rows"] == cold["source_rows"]
        a,b = warm["case"], cold["case"]
        assert {k:v for k,v in a.items() if k!="bus"} == {k:v for k,v in b.items() if k!="bus"}
        vdiff=[]; adiff=[]
        for u,v in zip(a["bus"],b["bus"],strict=True):
            assert u[:7]+u[9:] == v[:7]+v[9:] and v[8]==0
            if u[1]==1:
                assert v[7]==1.0
                vdiff.append(abs(u[7]-v[7]))
            if u[1] in (2,3):
                target, = {g[5] for g in a["gen"] if g[0]==u[0] and g[7]>0}
                assert u[7]==v[7]==target
            adiff.append(angle_diff(u[8]-a["bus"][refpos][8],v[8]-b["bus"][refpos][8]))
        out["input_contrasts"].append({"reverse":rev,"unchanged_gen_rows":len(a["gen"]),
              "offline_rows":sum(g[7]<=0 for g in a["gen"]), "pq_count":len(vdiff),
              "pq_vm_changed_above_1e-10":sum(x>1e-10 for x in vdiff),"pq_max_vm_change_pu":max(vdiff),
              "relative_angles_changed_above_1e-10":sum(x>1e-10 for x in adiff),"max_relative_angle_change_deg":max(adiff),
              "warm_reference_angle_deg":a["bus"][refpos][8]})
    for (cold,rev,limits,arm),r in idx.items():
        key = dict(cold=cold,reverse=rev,limits=limits,arm=arm)
        init=initialization(inputs[f"{cold}-{rev}"]["case"],r)
        row={**key,"initial":init,"status":r["status"],"trace":r.get("trace"),
             "newton_stage_iterations":[s.get("iterations") for s in r["stages"]] if arm!="matpower" else None,
             "native_reported_iterations":r.get("iterations"),"reason":r.get("reason")}
        if r["status"]=="assessed":
            checks=validate(canonical,r["state"])["maxima"]
            row["source_residual"]={k:checks[k] for k in ("bus_balance_p_pu","bus_balance_q_pu","terminal_equation_pu")}
        out["runs"].append(row)
        pairs=[]
        if cold: pairs.append(("vs_warm",idx[0,rev,limits,arm]))
        else: pairs.append(("vs_archived_warm",prior[rev,limits,arm]))
        if arm!="matpower": pairs.append(("vs_matpower",idx[cold,rev,limits,"matpower"]))
        if rev: pairs.append(("vs_order",idx[cold,0,limits,arm]))
        for kind,other in pairs:
            out["comparisons"].append({**key,"kind":kind,**compare(r,other,ref,base)})
    out["counts"]={"attempted":len(records),"assessed":sum(r["status"]=="assessed" for r in records),
        "initial_observed":sum(x["initial"]["observed"] for x in out["runs"]),
        "initial_matches":sum(x["initial"].get("matches",False) for x in out["runs"])}
    return out


if __name__=="__main__":
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    data=json.loads(gzip.decompress((folder/"cold_observations.json.gz").read_bytes()))
    results=summarize(data)
    assert results==json.loads((folder/"cold_endpoints.json").read_text())
    print(json.dumps(results["counts"]))
