"""Verify the measured claims against the archived set of published files."""
import argparse
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(report, evidence):
    require(report["source"]["sha256"] == evidence["source_sha256"], "source case changed")
    require(report["source"]["bus_types_restated"] == 93, "unexpected bus type normalization")
    require(set(report["datasets"]) == set(evidence["datasets"]), "published run set changed")
    for key, observed in report["datasets"].items():
        expected = evidence["datasets"][key]
        require(observed["file_sha256"] == expected["file_sha256"],
                f"{key}: published input changed; review the snapshot before comparing results")
        if not key.endswith("pf-qlim-v1"):
            continue
        failures = observed["controls"]["pv_control_failures"]
        grouped = {}
        for failure in failures:
            grouped.setdefault(failure["reason"], []).append(failure["bus"])
        require(grouped == expected["pv_failures_at_1e_6"], f"{key}: 1e-6 control signature changed")
        coarse = observed["conservative_controls"]["pv_control_failures"]
        require([f["bus"] for f in coarse] == expected["pv_failure_ids_at_1e_4"],
                f"{key}: 1e-4 control signature changed")

    pair = report["published_pairs"]["matpower vs helmpy"]
    for key in ("magnitude_outside_tol", "angle_outside_tol", "buses_outside_tol", "terminals_outside_tol"):
        require(pair[key] == evidence["published_pairs"]["matpower vs helmpy"][key],
                f"{key}: published discrepancy changed")
    require(1.22 < pair["max_terminal_pq_pu"] < 1.23, "the original out-of-family difference is absent")
    trial = report["switch_experiment"]
    for key in ("frozen_rounds", "release_rounds", "repair_from_frozen_rounds"):
        require(trial[key] == evidence["controlled_release"][key], f"{key}: switching sequence changed")
    for key in ("released_vs_matpower", "repaired_vs_matpower", "frozen_vs_helmpy"):
        require(trial[key]["max_vm_pu"] < 1e-8 and trial[key]["max_angle_rad"] < 1e-8 and
                trial[key]["max_terminal_pq_pu"] < 1e-8, f"{key}: expected convergence lost")
    for engine, trial in report["hypotheses"].items():
        recovered = trial["warm_start_reversible_vs_matpower"]
        require(recovered["max_terminal_pq_pu"] < 1e-8, f"warm-start recovery failed for {engine}")
        baseline = trial["basic_vs_matpower_basic"]
        require(baseline["buses_outside_tol"] == 0, f"negative AC control failed for {engine}")
    print("Pinned exports, observed regulator IDs, discrepancies and two-way switching control verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    evidence_path = Path(__file__).with_name("evidence.json")
    verify(json.loads(args.report.read_text()), json.loads(evidence_path.read_text()))
