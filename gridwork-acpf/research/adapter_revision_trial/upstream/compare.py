"""Pair the exact source rows from the prospective native version experiment."""
import argparse
import json
from collections import Counter
from pathlib import Path


def max_difference(left, right):
    if len(left) != len(right) or not left:
        raise ValueError("Unpaired result vectors")
    if isinstance(left[0], list):
        return max(max_difference(a, b) for a, b in zip(left, right))
    return max(abs(a - b) for a, b in zip(left, right))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    releases = ["3.5.5", "3.5.6"]
    a, b = [json.loads((args.directory / f"{v}.json").read_bytes()) for v in releases]
    if a["cases"] != b["cases"] or a["source_file_sha256"] != b["source_file_sha256"]:
        raise ValueError("Source models differ across releases")
    def index(result):
        return {(s["network"], s["profile"]): s for s in result["states"]}
    old, new = index(a), index(b)
    expected = {(n, p) for n in a["cases"] for p in ("basic", "qlim")}
    if set(old) != expected or set(new) != expected or len(expected) != 6:
        raise ValueError("Missing prospective cells")
    pairs = []
    for key in sorted(expected):
        x, y = old[key], new[key]
        row = {"network": key[0], "profile": key[1], "case_sha256": x["case_sha256"],
               "http": [s.get("http") for s in (x, y)], "status": [s["status"] for s in (x, y)],
               "decisions": [s.get("report", {}).get("decision") for s in (x, y)]}
        if all(s["status"] == "assessed" for s in (x, y)):
            if x["solution"]["bus_ids"] != y["solution"]["bus_ids"]:
                raise ValueError("Bus ordering mismatch")
            for field in ("vm_pu", "va_deg", "generation_by_bus_mva", "branch_from_mva", "branch_to_mva"):
                row["max_delta_" + field] = max_difference(x["solution"][field], y["solution"][field])
            row["paired_prediction_met"] = row["decisions"][0] == row["decisions"][1] and row["max_delta_vm_pu"] <= 1e-6
            row["branch_kinds"] = [dict(Counter(e["kind"] for e in s["mappings"]["branch"])) for s in (x, y)]
            row["reversed_terminal_rows"] = [[e["row"] for e in s["mappings"]["branch"]
                                              if e["source_ordered_sides"] != e["native_sides"]] for s in (x, y)]
        pairs.append(row)
        print("UPSTREAM_PAIR " + json.dumps(row))
    summary = {"releases": releases, "pairs": pairs, "accepted": sum(
        s["status"] == "assessed" and s["http"] == 200 and s["report"]["decision"] == "accepted"
        for i in (old, new) for s in i.values()), "planned_cells": 12,
        "assessed": sum(s["status"] == "assessed" for i in (old, new) for s in i.values())}
    (args.directory / "paired.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("UPSTREAM_SUMMARY " + json.dumps({k: v for k, v in summary.items() if k != "pairs"}))
    if summary["assessed"] != 12:
        raise SystemExit("One or more prospective cells lack a valid service response")


if __name__ == "__main__":
    main()
