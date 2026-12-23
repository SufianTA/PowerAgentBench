"""Recompute all phase-aligned, source-indexed RTS-73 comparison endpoints."""

import gzip
import json
from pathlib import Path


def peak(a,b,scale=1.0):
    if len(a)!=len(b) or not a:
        raise ValueError("incompatible endpoints")
    return max(abs(x-y) for x,y in zip(a,b))/scale


def compare(a,b,ref,base):
    if "state" not in a or "state" not in b:
        return {"status":"unassessed", "reasons": [x.get("reason") for x in (a,b) if x["status"]!="assessed"]}
    x,y=a["state"],b["state"]
    for field in ("bus_ids","branches","gen_bus"):
        assert x[field]==y[field]
    pos=x["bus_ids"].index(ref)
    angle=[abs((va-x["va"][pos]-vb+y["va"][pos]+180)%360-180) for va,vb in zip(x["va"],y["va"])]
    vm=peak(x["vm"],y["vm"])
    terminal=max(peak(xx,yy,base) for xx,yy in zip(x["terminal"],y["terminal"]))
    pg=peak([z[0] for z in x["gen"]],[z[0] for z in y["gen"]],base)
    qg=peak([z[1] for z in x["gen"]],[z[1] for z in y["gen"]],base)
    return {"status":"assessed", "max_vm_pu":vm, "max_relative_angle_deg":max(angle),
            "max_terminal_pu":terminal,"max_unit_p_pu":pg,"max_unit_q_pu":qg,
            "agreement":max(vm,terminal,pg,qg)<=1e-6 and max(angle)<=1e-5 and
                        a["active_reference_bus"]==b["active_reference_bus"]==ref}


def analyze(d):
    records={(r["arm"],r["limits"],r["reversed"]):r for r in d["observations"]}
    assert len(records)==len(d["observations"])==12
    assert d["source_sha256"]=="fe8f15a2391e2c92138b712d146b04c038f0727e8e9220e1c6065507ea12a22c"
    assert d["equivalent_sha256"]=="9eb0dcb5b16d062611efed4ebc30bc2a13ffffbbd8ba7602b01d9dba58716561"
    result={"reference":d["ref_bus"],"source_rows":d["ref_source_rows"],"attempts":[],"comparisons":[]}
    for (arm,limits,reverse),r in records.items():
        summary={k:r[k] for k in ("arm","reversed","limits","status","input_hash")}
        if "reference_q_stages" in r:
            summary["native_reference_q_stages_mvar"]=r["reference_q_stages"]
        if r["status"]=="assessed":
            rows=[r["state"]["gen"][i-1] for i in d["ref_source_rows"]]
            q=sum(v[1] for v in rows)
            summary.update(reference_pq=rows,reference_total_q_mvar=q,
                           reference_total_p_mw=sum(v[0] for v in rows))
            if arm=="parallel":
                for gen,p in zip(rows[1:],d["reference_schedule_mw"][1:]):
                    assert abs(gen[0]-p)<1e-8
                lower=sum(x[0] for x in d["reference_q_bounds"])
                upper=sum(x[1] for x in d["reference_q_bounds"])
                if limits: assert lower < q < upper
        else:
            summary.update(stage=r["stage"],reason=r["reason"])
        result["attempts"].append(summary)
    for limits in (0,1):
        for arm in ("matpower","direct","parallel"):
            both=[records[arm,limits,v] for v in (0,1)]
            result["comparisons"].append({"kind":"row_order","limits":limits,"arm":arm,
                                         **compare(*both,d["ref_bus"],d["base_mva"])})
            if arm=="matpower": continue
            for v in (0,1):
                result["comparisons"].append({"kind":"reference","limits":limits,"reversed":v,"arm":arm,
                    **compare(records["matpower",limits,v],records[arm,limits,v],d["ref_bus"],d["base_mva"])})
    return result


if __name__=="__main__":
    here=Path(__file__).resolve().parent
    doc=json.loads(gzip.decompress((here/"states.json.gz").read_bytes()))
    assert analyze(doc)==json.loads((here/"endpoints.json").read_bytes())
    print("Recomputed all twelve attempt records and fourteen original-source contrasts.")
