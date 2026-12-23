"""Validate paired scientific receipts from the two frozen native converter checkouts."""
import argparse
import json
from pathlib import Path

REVS=("083ea0e52924f018d11168805d699c5dccc77ceb","9860f086ccfa9b3a578b5a7c5c6a536e832fa183")
PUBLIC=("case1888rte","pglib_opf_case197_snem","pglib_opf_case588_sdet","pglib_opf_case793_goc")


def verify(folder):
    summary={}
    for rev in REVS:
        named={}
        for arm in ("stock","patched"):
            doc=json.loads((folder/(rev[:8]+"-"+arm+".json")).read_text())
            assert doc["upstream_commit"]==rev and doc["arm"]==arm
            records={r["name"]:r for r in doc["records"]}
            assert len(records)==len(doc["records"])==17
            named[arm]=records
        rows=[]
        for name,stock in named["stock"].items():
            fixed=named["patched"][name]
            assert stock["input_sha256"]==fixed["input_sha256"]
            assert stock["matpower_converged"] and fixed["matpower_converged"]
            assert fixed["status"]=="converged" and fixed["max_vm_gap_pu"]<1e-8
            assert fixed["max_terminal_component_gap"]<1e-6
            if name=="ref_forward":
                assert stock["status"]=="unavailable" and "reference" in stock["reason"].lower()
            else:
                assert stock["status"]=="converged"
            rows.append({"case":name,"base_vm_pu":stock.get("max_vm_gap_pu"),
                "fixed_vm_pu":fixed["max_vm_gap_pu"],"base_terminal_mw_or_mvar":stock.get("max_terminal_component_gap"),
                "fixed_terminal_mw_or_mvar":fixed["max_terminal_component_gap"],
                "base_quantity":stock.get("quantity"),"base_worst_row":stock.get("terminal_row")})
        for kind in ("pv","ref","pq","all_off","both_online","inactive_vg"):
            c=named["patched"]
            a,b=c[kind+"_forward"],c[kind+"_reverse"]
            for field in ("matpower_terminals","native_terminals"):
                assert max(abs(u-v) for x,y in zip(a[field],b[field]) for u,v in zip(x,y))<1e-8
        for name in ("pv_forward","inactive_vg_forward","case1888rte","pglib_opf_case588_sdet","pglib_opf_case793_goc"):
            assert named["stock"][name]["max_terminal_component_gap"]>1.
        summary[rev]=rows
    return summary


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("directory",type=Path)
    args=p.parse_args()
    summary=verify(args.directory)
    print(json.dumps(summary,indent=2))
