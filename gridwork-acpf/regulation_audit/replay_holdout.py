"""Post-study replay of the shipped HTTP audit on the locked experiment's eligible frozen states."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from check import ROOT
from system.test_server import running_server

STUDY = ROOT / "research/regulator_transfer"
sys.path.insert(0, str(STUDY))
from experiment import arm, canonical, describe, digest, NEWTON_BUDGET, scenario, SOLVE_TOL
from solver import solve


def replay(case_dir, matpower, destination):
    original = json.loads((STUDY / "results/holdout.json").read_bytes())
    paired = [r for r in original["rows"] if r["status"] == "paired"]
    inputs = {}
    for name in sorted({r["case"] for r in paired}):
        source = (matpower / "data" / (name + ".m")).read_bytes()
        if digest(source) != original["sources"][name]["source_sha256"]:
            raise ValueError(f"Original source changed: {name}")
        inputs[name] = json.loads((case_dir / (name + ".json")).read_bytes())
    results, confusion = [], Counter()
    with tempfile.TemporaryDirectory() as tmp, running_server(Path(tmp) / "audit.sqlite") as port:
        for row in paired:
            case = scenario(inputs[row["case"]], row["load"], row["q_width"])
            if digest(canonical(case)) != row["case_sha256"]:
                raise ValueError(f"Transformed input changed for {row['case']}")
            controls, _ = describe(case)
            initial = solve(case, enforce_q_limits=False, tolerance=SOLVE_TOL, max_iterations=NEWTON_BUDGET)
            if not initial["converged"]:
                raise RuntimeError("Previously eligible initial state could not be recreated")
            trace, state = arm(case, initial, controls, release=False)
            if trace["status"] != "converged" or state is None:
                raise RuntimeError("Previously eligible frozen state could not be recreated")
            payload = canonical({"case": case, "profile": "qlim", "solution": state})
            request = Request(f"http://127.0.0.1:{port}/api/regulation-audit", data=payload,
                              headers={"Content-Type": "application/json"})
            try:
                response = urlopen(request, timeout=30)
            except HTTPError as exc:
                response = exc
            with response:
                code = response.status
                report = json.load(response)
            if report.get("request_sha256") != hashlib.sha256(payload).hexdigest():
                raise ValueError("Returned HTTP receipt cannot be paired with request")
            expected = "accepted" if row["freeze"]["audit"]["passed"] else "inconsistent"
            decision = report["decision"]
            flag = decision == "inconsistent"
            label = row["primary_label"]
            category = ("indeterminate" if decision == "indeterminate" else
                        ("flagged_material" if label else "flagged_below_threshold") if flag else
                        ("accepted_material" if label else "accepted_below_threshold"))
            confusion[category] += 1
            results.append({"case": row["case"], "load": row["load"], "q_width": row["q_width"],
                            "case_sha256": row["case_sha256"], "solver_state_sha256": digest(canonical(state)),
                            "request_sha256": report["request_sha256"], "http_status": code,
                            "decision": decision, "study_audit_decision": expected, "material_voltage_divergence": label,
                            "paired_max_vm_difference_pu": row["difference"]["max_vm_pu"],
                            "failing_checks": report.get("failing_checks"), "reason": report.get("reason"),
                            "pv_violations": report.get("pv_violations"), "witnesses": report.get("witnesses", [])})
    mismatches = sum(r["decision"] != r["study_audit_decision"] for r in results)
    summary = {"planned": len(original["rows"]), "paired_replayed": len(results),
               "study_vs_service_disagreements": mismatches, "by_material_endpoint": dict(confusion),
               "original_record_sha256": digest((STUDY/"results/holdout.json").read_bytes())}
    destination.write_text(json.dumps({"summary": summary, "results": results}, indent=2, allow_nan=False))
    print("SERVICE_HOLDOUT", json.dumps(summary))
    print("SERVICE_ROWS", json.dumps(results, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-dir", type=Path, required=True)
    parser.add_argument("--matpower", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("service-holdout.json"))
    args = parser.parse_args()
    replay(args.case_dir, args.matpower, args.out)
