"""Gate the registered benchmark outcomes independently of the measurement process."""
import argparse
import json
from pathlib import Path


def check(data):
    studies=data["cases"]
    assert len(studies)==23 and len({r["name"] for r in studies})==23
    for item in studies:
        arms=item["run"]
        expected={"candidate","stock","charging_only","series_only"}
        if item["design"]=="public_case":
            expected.add("matpower")
        assert set(arms)==expected
        run=arms["candidate"]
        assert run["status"]=="assessed" and not run["branch_rows_above_1e_6_pu"]
        assert run["max_own_state"]["abs_delta"]<1e-7
        for meter in run["native_shunts"]:
            assert meter["side"] in ("from","to") and meter["native_p_mw"]==0
        if item["name"]=="case1888rte":
            assert run["decision"]=="indeterminate" and "58" in run["reason"]
            assert run["versus_matpower"]["terminal"]["abs_delta"]>1.
        else:
            assert run["decision"]=="accepted"
    byname={r["name"]:r["run"] for r in studies}
    assert byname["case300"]["stock"]["max_own_state"]["abs_delta"]>1000
    assert byname["case300"]["candidate"]["versus_matpower"]["terminal"]["abs_delta"]<1e-6
    assert not byname["case39"]["candidate"]["flipped_rows"] and not byname["case39"]["candidate"]["native_shunts"]
    for arm,count in (("stock",5),("series_only",11),("charging_only",10),("candidate",20)):
        observed=sum(r["run"][arm].get("decision")=="accepted" for r in studies if r["design"]=="constructed")
        assert observed==count,(arm,observed,count)
    assert byname["case300"]["series_only"]["decision"]=="accepted"
    assert byname["case300"]["charging_only"]["max_own_state"]["abs_delta"]>1000
    assert len(byname["case1888rte"]["series_only"]["branch_rows_above_1e_6_pu"])==2
    print("23 candidate states and four ablation arms verified, including the French full-source abstention.")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("ledger",type=Path)
    check(json.loads(ap.parse_args().ledger.read_text()))
