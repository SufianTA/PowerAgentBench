"""Recheck the branch-service results, negative control and coverage from the native receipts."""
import json
from pathlib import Path


def verify(doc):
    arms = {r["arm"]: r for r in doc["arms"]}
    assert len(doc["arms"]) == 4 and set(arms) == {"stock", "generator", "branch", "both"}
    for arm, row in arms.items():
        repaired = arm in ("branch","both")
        assert set(row["synthetic"]) == {"line","trafo","impedance"}
        for kind, observations in row["synthetic"].items():
            on, off, removed = [observations[x] for x in ("online","offline","removed")]
            assert on["native_online"] and max(map(abs,on["terminal_mw_mvar"]))>1
            assert off["native_online"] == (not repaired and kind!="line")
            if off["native_online"]:
                assert abs(off["load_vm_pu"]-on["load_vm_pu"])<1e-9
                assert abs(off["load_vm_pu"]-removed["load_vm_pu"])>1e-5
            else:
                assert max(map(abs,off["terminal_mw_mvar"]))<1e-8
                assert abs(off["load_vm_pu"]-removed["load_vm_pu"])<1e-9
        for name, bus_count, branch_count, wrongly_on in (
            ("pglib_opf_case2736sp_k",2736,3504,4), ("pglib_opf_case7336_epigrids",7336,11521,2)
        ):
            measured=row["public"][name]
            assert measured["voltage_pu"]["finite_components"] == measured["voltage_pu"]["total_components"] == bus_count
            if repaired:
                assert measured["branch_service_mismatches"] == [] and measured["status"]=="assessed"
                terminal=measured["terminal_pu"]
                assert terminal["total_components"]==terminal["finite_components"]==4*branch_count
                if arm=="branch" and name=="pglib_opf_case2736sp_k":
                    assert terminal["max_finite_gap"]>2.9
                else:
                    assert max(terminal["max_finite_gap"], measured["voltage_pu"]["max_finite_gap"])<1e-10
            else:
                assert measured["mismatch_counts"]=={"trafo":wrongly_on}
                assert len(measured["branch_service_mismatches"])==wrongly_on and measured["stage"]=="project"
                assert all(not x["source_online"] and x["native_online"] for x in measured["branch_service_mismatches"])
                assert measured["status"]=="unavailable" and "terminal_pu" not in measured
    negative="pglib_opf_case7336_epigrids"
    for a,b,field in (("stock","generator","voltage_pu"),("branch","both","terminal_pu")):
        assert arms[a]["public"][negative][field] == arms[b]["public"][negative][field]
    print("Verified 36 synthetic solves, eight public converter solves and all recorded branch service flags.")


if __name__=="__main__":
    verify(json.loads(Path(__file__).with_name("projection.json").read_bytes()))
