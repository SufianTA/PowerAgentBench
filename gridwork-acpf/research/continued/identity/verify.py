"""Check the saved native verdicts against their declared measurement contract."""

import json
import math
from pathlib import Path


HERE = Path(__file__).resolve().parent
TOLERANCES = {"bus_vm_pu": 1e-6, "bus_va_degree": 1e-5, "branch_p_mw": 1e-6,
              "branch_q_mvar": 1e-6, "gen_p_mw": 1e-6, "gen_q_mvar": 1e-6}


def verify_identity(arms):
    assert [arm["arm"] for arm in arms] == ["stock", "released", "quantity"]
    assert len({arm["source_sha256"] for arm in arms}) == 3
    patterns = {}
    for arm in arms:
        assert len(arm["checks"]) == len({r["name"] for r in arm["checks"]}) == 24
        assert arm["roles"] == arms[0]["roles"]
        assert arm["clean_vm"] == arms[0]["clean_vm"]
        choices = {}
        for reading in arm["checks"]:
            bounds = {**TOLERANCES, **reading["overrides"]}
            deltas = reading["predicted_max_deltas"]
            assert set(deltas) == set(TOLERANCES)
            assert all(math.isfinite(x) and x >= 0 for x in deltas.values())
            wanted = all(bounds[key] is None or value < bounds[key] for key, value in deltas.items())
            assert wanted == reading["expected_accept"]
            if wanted != reading["native_accept"]:
                choices[reading["name"]] = "false rejection" if wanted else "false acceptance"
        patterns[arm["arm"]] = choices
    assert patterns["quantity"] == {}
    assert set(patterns["stock"]) - set(patterns["released"]) == {"one_unit_p", "same_bus_opposed_p"}
    assert len(patterns["released"]) == 12 and set(patterns["released"].values()) == {"false rejection"}
    print("Declared and native decision differences:", {k: len(v) for k, v in patterns.items()})


def verify_panel(arms):
    by_name = {arm["arm"]: arm for arm in arms}
    assert set(by_name) == {"released", "quantity"}
    names = ["case9", "case14", "case30", "case57", "case118", "case300"]
    for arm in arms:
        assert [c["name"] for c in arm["cases"]] == names
    rows = zip(by_name["released"]["cases"], by_name["quantity"]["cases"])
    counts = {"selected": len(names), "assessed": 0, "clean_match": 0, "within_rounded": 0,
              "released_rounded_accept": 0, "corrected_rounded_accept": 0}
    for old, new in rows:
        assert old["source_sha256"] == new["source_sha256"] and old["status"] == new["status"]
        if old["status"] == "unavailable":
            assert old["reason"] and new["reason"]
            continue
        counts["assessed"] += 1
        for variant in ("native_precision", "five_decimal_angles"):
            a, b = old["results"][variant], new["results"][variant]
            for key in ("max_vm_delta_pu", "max_angle_delta_deg"):
                assert a[key] == b[key] and a[key] >= 0 and math.isfinite(a[key])
            wanted = a["max_vm_delta_pu"] < 1e-6 and a["max_angle_delta_deg"] < 1e-5
            assert wanted == a["expected_accept"] == b["expected_accept"] == b["native_accept"]
            assert a["native_accept"] == (max(a["max_vm_delta_pu"], a["max_angle_delta_deg"]) < 1e-6)
            if variant == "native_precision":
                counts["clean_match"] += wanted and a["native_accept"]
            else:
                counts["within_rounded"] += wanted
                counts["released_rounded_accept"] += a["native_accept"]
                counts["corrected_rounded_accept"] += b["native_accept"]
    print("External numerical precision panel:", counts)
    return counts


def verify_nominal(arms):
    by_name = {arm["arm"]: arm for arm in arms}
    assert set(by_name) == {"released", "quantity"}
    for arm in arms:
        assert [c["name"] for c in arm["cases"]] == ["case14", "case57"]
        for case in arm["cases"]:
            assert case["all_original_kv_zero"]
            assert case["matpower_format_pypower_reference_max_change_all_variant_vm_va_pq"] == 0
            assert all(v == 0 for v in case["native_bus_difference_110_to_220"].values())
            variants = case["variants"]
            assert [r["nominal_kv"] for r in variants] == [0, 110, 220]
            assert variants[0]["status"] == "unavailable"
            assert variants[1]["results"] == variants[2]["results"]
            for v in variants[1:]:
                a = v["results"]["rounded"]
                assert a["max_vm_pu"] < 1e-6 < a["max_va_deg"] < 1e-5
                assert a["expected_accept"] and a["native_accept"] == (arm["arm"] == "quantity")
    print("Two original zero-kV cases remain unobserved; both positive-base variants verified in each arm.")


if __name__ == "__main__":
    verify_identity(json.loads((HERE / "identity.json").read_bytes()))
    verify_panel(json.loads((HERE / "precision.json").read_bytes()))
    verify_nominal(json.loads((HERE / "nominal.json").read_bytes()))
