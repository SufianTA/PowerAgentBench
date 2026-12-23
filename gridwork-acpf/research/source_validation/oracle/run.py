"""Run a released PowerGrid CLI out of process and record its observed decisions."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from generate import source, variants


def encoded(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob(path):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def cli(script, args, allowed):
    result = subprocess.run([sys.executable, str(script), *map(str, args)],
                            capture_output=True, check=False)
    if result.returncode not in allowed:
        raise RuntimeError((result.returncode, result.stderr.decode(), result.stdout[:400]))
    return json.loads(result.stdout), result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reviewer", type=Path, help="path to adapter_review/review.py")
    parser.add_argument("output", type=Path, help="new output directory")
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False, parents=True)
    root = args.reviewer.resolve().parents[1]
    methods = ("convergence", "voltage", "physics_without_terminals", "physics")
    summary = {
        "schema": "multiport-source-conformance/1", "tolerance": 1e-6,
        "reviewer_blobs": {str(name): git_blob(root / name) for name in
                           ("adapter_review/review.py", "regulation_audit/check.py", "audit.py")},
        "profile_modes": Counter(), "methods": {m: Counter() for m in methods},
        "max_original_residuals": {}, "source_rows": [], "single_terminal": Counter(),
        "families": {}, "mismatches": [], "one_cli": [], "max_oracle_closure_pu": 0.,
    }
    header = ["seed", "id", "case_sha256", "state_sha256", "expected", *methods,
              "expected_witness", "expected_quantity", "observed_witness", "observed_quantity"]
    with tempfile.TemporaryDirectory() as temp, (args.output / "rows.csv").open(
            "w", newline="", encoding="utf-8") as output:
        tmp = Path(temp)
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(header)
        for seed in range(1211, 1235):
            case, state, facts = source(seed)
            summary["profile_modes"][facts["mode"]] += 1
            summary["max_oracle_closure_pu"] = max(summary["max_oracle_closure_pu"],
                                                   facts["closure_pu"])
            batch, labels = zip(*variants(seed))
            data = encoded(batch)
            (tmp / "batch.json").write_bytes(data)
            report, _ = cli(args.reviewer, ["trial", tmp / "batch.json", "--repeats", 1], {0})
            if report["batch_sha256"] != digest(data):
                raise ValueError("Reviewer identified different inputs")
            if [r["id"] for r in report["rows"]] != [r["id"] for r in batch]:
                raise ValueError("Trial result identity/order changed")
            seed_counts = Counter()
            for obs, example, label in zip(report["rows"], batch, labels):
                decisions = {k: obs["methods"][k]["decision"] for k in methods}
                expected = label["expected"]
                answer = obs["methods"]["physics"]
                witness = answer.get("witness") or {}
                location, quantity = witness.get("location"), witness.get("quantity")
                for method, actual in decisions.items():
                    summary["methods"][method][f"{expected}/{actual}"] += 1
                family = label["family"]
                summary["families"].setdefault(family, Counter())[f"{expected}/{answer['decision']}"] += 1
                seed_counts[f"{expected}/{answer['decision']}"] += 1
                if family == "original":
                    for k, v in answer.get("max_residuals", {}).items():
                        summary["max_original_residuals"][k] = max(
                            summary["max_original_residuals"].get(k, 0.), v)
                wanted_terminal = label["terminal"]
                if wanted_terminal:
                    status = "exact" if wanted_terminal == (location, quantity) else "different"
                    summary["single_terminal"][status] += 1
                writer.writerow([seed, example["id"], digest(encoded(example["case"])),
                                 digest(encoded(example["solution"])), expected, *decisions.values(),
                                 *(wanted_terminal or ("", "")), location, quantity])
                if answer["decision"] != expected or (wanted_terminal and
                                                       wanted_terminal != (location, quantity)):
                    summary["mismatches"].append({"id": example["id"], "expected": expected,
                                                  "observed": answer, "wanted_terminal": wanted_terminal})
                if seed == 1211 and family in {"original", "masked-fixed-schedule"}:
                    (tmp / "case.json").write_bytes(encoded(example["case"]))
                    (tmp / "state.json").write_bytes(encoded(example["solution"]))
                    single, code = cli(args.reviewer, ["one", tmp / "case.json", tmp / "state.json",
                                      "--profile", example["profile"]], {0, 2, 3})
                    summary["one_cli"].append({"id": example["id"], "expected": expected,
                                               "exit": code, "observed": single["decision"],
                                               "witness": single["methods"]["physics"].get("witness")})
                    if single["decision"] != decisions["physics"]:
                        raise ValueError("Single-case CLI disagrees with batch")
            summary["source_rows"].append({"seed": seed, "source_sha256": digest(encoded(case)),
                "batch_sha256": digest(data), "profile": facts["profile"], "mode": facts["mode"],
                "buses": len(case["bus"]), "branches": len(case["branch"]), "counts": seed_counts})
    summary["row_ledger_sha256"] = digest((args.output / "rows.csv").read_bytes())
    (args.output / "results.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n",
                                              encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("methods", "single_terminal", "max_original_residuals",
                                             "max_oracle_closure_pu", "row_ledger_sha256")},
                     indent=2))
    return 1 if summary["mismatches"] else 0


if __name__ == "__main__":
    sys.exit(main())
