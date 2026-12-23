"""Verify the committed panel, cross-version input identity, controls, and published numbers."""
from collections import Counter
import json
import math
from pathlib import Path


HERE = Path(__file__).resolve().parent
NAMES = ["case300", "case1888rte", *[f"fixture_{i:02d}" for i in range(1, 21)]]
REVISION = {
    "release": "fe517927858f8ffb8ef28db5a15f1a175f57dbbd",
    "release-adapter": "fe517927858f8ffb8ef28db5a15f1a175f57dbbd",
    "upstream-parent": "889abde6b49ff8413766ac37fcb4269307c33095",
    "upstream-fix": "083ea0e52924f018d11168805d699c5dccc77ceb",
}


def check(folder=HERE):
    ledgers = {arm: json.loads((folder / (arm + ".json")).read_bytes()) for arm in REVISION}
    for arm, data in ledgers.items():
        improved = arm in {"release-adapter", "upstream-fix"}
        assert data["arm"] == arm and data["source_revision"] == REVISION[arm]
        assert [r["name"] for r in data["rows"]] == NAMES
        for r, baseline in zip(data["rows"], ledgers["release"]["rows"]):
            for key in ("case_sha256", "source_file_sha256", "matpower_own_state", "initialization", "branches"):
                assert r[key] == baseline[key], (arm, r["name"], key)
            assert r["matpower_converged"] and r["matpower_own_state"]["abs_delta"] < 1e-7
        ieee, french, *fixtures = data["rows"]
        counts = Counter(f["decision"] for f in fixtures)
        expected = {"accepted": 20} if improved else {"accepted": 5, "inconsistent": 15}
        assert counts == expected
        assert all(f["converged"] for f in fixtures)
        assert ieee["converged"] and (ieee["decision"] == "accepted") == improved
        assert (ieee["own_state"]["abs_delta"] < 1e-7) == improved
        if improved:
            assert all(f["over_1e_6_pu"] == 0 for f in fixtures + [ieee, french])
            assert french["decision"] == "indeterminate" and "58" in french["reason"]
            assert french["converged"] and french["own_state"]["abs_delta"] < 1e-7
            assert math.isclose(french["versus_matpower"]["terminal"]["abs_delta"], 4.6914614, abs_tol=1e-6)
        else:
            assert ieee["own_state"]["abs_delta"] > 1000
            assert french["stage"] == "solve" and not french["converged"]
        if arm != "release-adapter":
            assert all(r["upstream_validate_from_ppc"]["matched"] == (r["decision"] == "accepted") for r in fixtures)
            controls = {v["label"]: v for v in fixtures[0]["reading_controls"]}
            assert set(controls) == {"clean", "generator_P", "generator_Q", "branch_P"}
            assert controls["clean"]["decision"] == "accepted"
            assert controls["clean"]["native_match"] and controls["generator_P"]["native_match"]
            assert all(not controls[k]["native_match"] for k in ("generator_Q", "branch_P"))
            for k, check_name in (("generator_P", "reported_generation_pu"), ("generator_Q", "reported_generation_pu"),
                                  ("branch_P", "reported_terminal_powers_pu")):
                assert controls[k]["decision"] == "inconsistent"
                assert controls[k]["failing_checks"] == [check_name]
                assert math.isclose(controls[k]["max_residuals"][check_name], 0.01, abs_tol=1e-9)
            assert fixtures[0]["request_sha256"] == controls["clean"]["request_sha256"]
    stock_runs = {ledgers[a]["runner_commit"] for a in ("release", "upstream-parent", "upstream-fix")}
    assert stock_runs == {"907626d0ac56090ccd12ac80f081754dab011e34"}
    assert ledgers["release-adapter"]["runner_commit"] in stock_runs | {"f054c06b91fae64804adfd0f84178fe54771b0bf"}
    assert ledgers["upstream-parent"]["versions"] == ledgers["upstream-fix"]["versions"]
    assert ledgers["release"]["versions"] == ledgers["release-adapter"]["versions"]
    paired = json.loads((folder / "validator-paired.json").read_bytes())
    before, after = paired["original"], paired["patched"]
    assert before["revision"] == after["revision"] == "9860f086ccfa9b3a578b5a7c5c6a536e832fa183"
    assert before["versions"] == after["versions"] and before["converter_sha256"] != after["converter_sha256"]
    assert [p["label"] for p in before["controls"]] == ["clean", "generator_P", "generator_Q", "branch_P"]
    assert [p["native_match"] for p in before["controls"]] == [True, True, False, False]
    assert [p["native_match"] for p in after["controls"]] == [True, False, False, False]
    assert [p["request_sha256"] for p in before["controls"]] == [p["request_sha256"] for p in after["controls"]]
    assert before["restored_request_sha256"] == after["restored_request_sha256"] == after["controls"][0]["request_sha256"]
    print("Verified 88 native attempts, three stock four-condition controls and the paired one-line validator correction.")


if __name__ == "__main__":
    check()
