"""Verify the archived fixed-dispatch bounds, measured source readings and scope."""
from collections import Counter
from decimal import Decimal as D
import json
import lzma
import math
from pathlib import Path

from study import independent_native


HERE=Path(__file__).resolve().parent


def load(name):
    with lzma.open(HERE/(name+".json.xz"),"rb") as f:
        return json.load(f)


def verify(ledger,native):
    rows=ledger["cases"]
    assert len(rows)==len(native)==66
    native={r["path"]:r for r in native}
    assert rows.keys()==native.keys()
    counts=Counter()
    for name,row in rows.items():
        assert len(row["source_sha256"])==64 and len(row["source_git_blob"])==40
        assert row["native_source_check"]==independent_native(name,native[name],row)
        if row["status"]=="unassessed":
            assert row["reason"]
            counts["unassessed"]+=1
            continue
        assert row["status"]=="assessed"
        counts["assessed"]+=1
        available=row["reference_units"]
        assert available and all(g["source_row"]<h["source_row"] for g,h in zip(available,available[1:]))
        assert all(D(g["pmax_mw"])>=D(g["pmin_mw"]) for g in available)
        for label,units,rest in (("all_reference_flexible",available,[]),
                                 ("first_reference_flexible",available[:1],available[1:])):
            measure=row[label]
            x=sum((D(g["pmax_mw"]) for g in units),D(0))
            y=sum((D(g["pg_mw"]) for g in rest),D(0))
            upper=D(row["nonreference_fixed_pg_mw"])+x+y
            gap=D(row["signed_demand_mw"])-upper
            assert x==D(measure["flexible_reference_capacity_mw"]) and y==D(measure["held_reference_dispatch_mw"])
            assert D(measure["generation_upper_bound_mw"])==upper
            assert gap==D(measure["demand_minus_upper_bound_mw"])
            assert max(D(0),gap)==D(measure["minimum_shortage_mw"])
            assert measure["verdict"]==("certified_shortage" if gap>0 else "inconclusive")
            counts[label+"_"+measure["verdict"]]+=1
    rts=rows["pglib_opf_case73_ieee_rts.m"]
    assert D(rts["signed_demand_mw"])==D("8550") and D(rts["nonreference_fixed_pg_mw"])==D("6262.5")
    assert D(rts["all_reference_flexible"]["minimum_shortage_mw"])==D("1696.5")
    assert D(rts["first_reference_flexible"]["minimum_shortage_mw"])==D("1824.5")
    c=ledger["case73_native_crosscheck"]
    assert math.isclose(c["branch_loss_mw"]+c["bus_shunt_real_mw"],c["total_solved_pg_mw"]-8550,abs_tol=1e-6)
    assert math.isclose(c["first_reference_excess_over_pmax_mw"],1824.5+c["solved_generation_minus_demand_mw"],abs_tol=1e-6)
    assert math.isclose(c["all_reference_excess_over_combined_pmax_mw"],1696.5+c["solved_generation_minus_demand_mw"],abs_tol=1e-6)
    return counts


if __name__=="__main__":
    for key,value in sorted(verify(load("dispatch"),load("native-source")).items()):
        print(key,value)
