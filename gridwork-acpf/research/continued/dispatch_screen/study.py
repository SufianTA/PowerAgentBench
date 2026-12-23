"""Evaluate the frozen public corpus, bind input hashes and compare native source sums."""
import argparse
import hashlib
import json
import lzma
import math
from pathlib import Path
from screen import literal_case, screen


def independent_native(source, native, record):
    if record["status"]!="assessed":
        return "unassessed_input" if "error" in native or not native["numeric_profile"] else "literal_reader_outside_profile"
    if native.get("error") or not native["numeric_profile"]:
        raise ValueError(f"Native eligibility mismatch on {source}")
    a,b=record["all_reference_flexible"],record["first_reference_flexible"]
    pairs=[(record["signed_demand_mw"],native["signed_demand"]),
           (record["nonreference_fixed_pg_mw"],native["fixed_nonref"]),
           (a["flexible_reference_capacity_mw"],native["pmax_all"]),
           (b["flexible_reference_capacity_mw"],native["pmax_first"]),
           (b["held_reference_dispatch_mw"],native["held"]),
           (a["demand_minus_upper_bound_mw"],native["all_gap"]),
           (b["demand_minus_upper_bound_mw"],native["first_gap"])]
    assert all(math.isclose(float(x),y,abs_tol=1e-6,rel_tol=1e-13) for x,y in pairs)
    assert record["reference_bus"]==native["ref_bus"]
    assert len(record["reference_units"])==native["reference_count"]
    assert record["reference_units"][0]["source_row"]==native["first_source_row"]
    return "agrees"


def circuit_crosscheck(case,cert,folder):
    def read(name):
        return json.loads(lzma.decompress((folder/(name+".json.xz")).read_bytes()))
    meta,states=read("natural"),read("states")
    assert cert["source_sha256"]==meta["source_sha256"]
    rec=next(x for x in meta["attempts"] if x["engine"]=="matpower" and not x["enforce"] and not x["reverse"])
    state=states[rec["state_sha256"]]
    assert hashlib.sha256(json.dumps(state,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()==rec["state_sha256"]
    ids=state["bus_ids"]; vm=dict(zip(ids,state["vm_pu"]))
    branches=math.fsum(x[0]+x[2] for x in state["terminal_mw_mvar"])
    shunts=math.fsum(float(b[4])*vm[int(b[0])]**2 for b in case["bus"])
    online=[g for g in state["all_generators"] if g[8]>0]
    observed_total=math.fsum(g[3] for g in online)
    d=float(cert["signed_demand_mw"])
    refs=[g for g in online if g[2]==cert["reference_bus"]]
    first=next(g for g in refs if g[0]==cert["reference_units"][0]["source_row"])
    imputed_loss=observed_total-d
    assert abs(imputed_loss-branches-shunts)<1e-6
    nonref=math.fsum(g[3] for g in online if g[2]!=cert["reference_bus"])
    assert abs(nonref-float(cert["nonreference_fixed_pg_mw"]))<1e-8
    for g,source in zip(refs,cert["reference_units"]):
        assert g[0]==source["source_row"]
        if g[0]!=first[0]:
            assert abs(g[3]-float(source["pg_mw"]))<1e-8
    excess_first=first[3]-float(cert["reference_units"][0]["pmax_mw"])
    excess_all=math.fsum(g[3] for g in refs)-float(cert["all_reference_flexible"]["flexible_reference_capacity_mw"])
    for value,label in [(excess_first,"first_reference_flexible"),(excess_all,"all_reference_flexible")]:
        assert abs(value-float(cert[label]["minimum_shortage_mw"])-imputed_loss)<1e-7
    return dict(native_state_sha256=rec["state_sha256"],native_run=meta["run"],total_solved_pg_mw=observed_total,
                first_reference_pg_mw=first[3],total_reference_pg_mw=math.fsum(g[3] for g in refs),
                branch_loss_mw=branches,bus_shunt_real_mw=shunts,solved_generation_minus_demand_mw=imputed_loss,
                first_reference_excess_over_pmax_mw=excess_first,all_reference_excess_over_combined_pmax_mw=excess_all)


def run(roster_file, native_file, cases, natural_folder):
    roster=json.loads(roster_file.read_bytes())
    native=json.loads(native_file.read_bytes())
    assert roster["commit"]=="dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3"
    assert len(roster["sources"])==66 and len(native)==66
    native_by_name={row["path"]:row for row in native}
    records={}
    for entry in roster["sources"]:
        name=entry["path"]
        assert name not in records and Path(name).name==name
        raw=(cases/name).read_bytes()
        git_id=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        assert len(raw)==entry["size"] and git_id==entry["sha"]
        record=screen(raw)
        record["native_source_check"]=independent_native(name,native_by_name[name],record)
        record["source_git_blob"]=git_id
        records[name]=record
    name="pglib_opf_case73_ieee_rts.m"
    cross=circuit_crosscheck(literal_case((cases/name).read_bytes()),records[name],natural_folder)
    return dict(schema=1,pglib_source=roster["commit"],roster_sha256=hashlib.sha256(roster_file.read_bytes()).hexdigest(),
                cases=records,case73_native_crosscheck=cross)


if __name__=="__main__":
    args=argparse.ArgumentParser()
    for n in ("roster","native","cases","natural","output"):
        args.add_argument(n,type=Path)
    p=args.parse_args()
    data=run(p.roster,p.native,p.cases,p.natural)
    p.output.write_bytes(json.dumps(data,indent=2,sort_keys=True).encode()+b"\n")
