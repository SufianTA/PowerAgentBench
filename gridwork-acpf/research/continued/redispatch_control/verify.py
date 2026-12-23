"""Recompute RTS-73 witness feasibility and AC comparisons with the standard library."""

import gzip
import json
from pathlib import Path

from witness import validate


def compare(left,right,bus,base):
    if left.get("status")!="assessed" or right.get("status")!="assessed":
        return {"status":"unassessed","reasons":[s.get("reason",s["status"]) for s in (left,right) if s["status"]!="assessed"]}
    a,b=left["state"],right["state"]
    for key in ("bus_ids","gen_bus","branches"):
        assert a[key]==b[key]
    idx=a["bus_ids"].index(bus)
    vm=max(abs(x-y) for x,y in zip(a["vm"],b["vm"],strict=True))
    angle=max(abs((x-a["va"][idx] - y+b["va"][idx]+180)%360-180)
              for x,y in zip(a["va"],b["va"],strict=True))
    term=max(abs(x-y)/base for leftrow,rightrow in zip(a["terminal"],b["terminal"],strict=True)
             for x,y in zip(leftrow,rightrow,strict=True))
    totals={}
    pg=qg=0.
    for i,leftrow,rightrow in zip(a["gen_bus"],a["gen"],b["gen"],strict=True):
        change=complex(*leftrow)-complex(*rightrow)
        totals[i]=totals.get(i,0j)+change
        pg=max(pg,abs(change.real)/base)
        qg=max(qg,abs(change.imag)/base)
    total=max(max(abs(v.real),abs(v.imag))/base for v in totals.values())
    ok=max(vm,term,total)<=1e-6 and angle<=1e-5
    return {"status":"assessed","max_vm_pu":vm,"max_angle_deg":angle,"max_terminal_pu":term,
            "max_bus_gen_pq_pu":total,"max_unit_p_pu":pg,"max_unit_q_pu":qg,
            "electrical_agreement":ok,"unit_agreement":max(pg,qg)<=1e-6}


def summarize(d):
    out={"source_sha256":d["source_sha256"],"opf_status":d["opf_status"],"checks":None,"attempts":[],"comparisons":[]}
    if not d["opf_status"]["success"]:
        return out
    original=d["original"]; s=d["state"]; checks=validate(original,s)
    assert checks==d["checks"]
    out["checks"]=checks
    if not checks["passes"]:
        return out
    ref,=[int(r[0]) for r in original["bus"] if r[1]==3]
    base=original["baseMVA"]
    mask=[i for i,r in enumerate(original["gen"]) if r[0]==ref and r[7]>0]
    obs={(x["arm"],x["limits"],x["reverse"]):x for x in d["observations"]}
    assert len(obs)==len(d["observations"])==12
    opf={"status":"assessed","state":s}
    before=[r[1] for r in original["gen"]]
    out["redispatch"]={"original_total_pg_mw":sum(before),"opf_total_pg_mw":sum(x[0] for x in s["gen"]),
       "sum_absolute_pg_change_mw":sum(abs(row[0]-p) for row,p in zip(s["gen"],before,strict=True)),
       "max_absolute_pg_change_mw":max(abs(row[0]-p) for row,p in zip(s["gen"],before,strict=True)),
       "reference_bus":ref,"source_ref_rows":[i+1 for i in mask],"opf_ref_pq":[s["gen"][i] for i in mask],
       "derived_input_hashes":d["derived_input_hashes"]}
    for key,r in obs.items():
        arm,limits,reverse=key
        entry={k:r[k] for k in ("arm","limits","reverse","status")}
        for attr in ("stage","reason","active_reference_bus","reference_q_stages"):
            if attr in r: entry[attr]=r[attr]
        if r["status"]=="assessed":
            entry["reference_pq"]=[r["state"]["gen"][i] for i in mask]
        out["attempts"].append(entry)
        out["comparisons"].append({"kind":"vs_acopf","arm":arm,"limits":limits,"reverse":reverse,
                                   **compare(opf,r,ref,base)})
        if arm!="matpower":
            out["comparisons"].append({"kind":"vs_matpower_pf","arm":arm,"limits":limits,"reverse":reverse,
                                       **compare(obs["matpower",limits,reverse],r,ref,base)})
        if not reverse:
            out["comparisons"].append({"kind":"order","arm":arm,"limits":limits,
                                       **compare(r,obs[arm,limits,1],ref,base)})
    return out


if __name__=="__main__":
    from verify_case_archive import verify_case_archive

    here=Path(__file__).resolve().parent
    d=json.loads(gzip.decompress((here/"evidence.json.gz").read_bytes()))
    assert summarize(d)==json.loads((here/"endpoints.json").read_bytes())
    if d["derived_input_hashes"]:
        verify_case_archive(here, d)
    print("Recomputed AC-OPF feasibility, PF contrasts, and verified the archived literal input matrices and attribution.")
