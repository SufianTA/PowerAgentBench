"""Score voltage magnitude and terminal power against the frozen MATPOWER reference."""

import csv
import json
import math
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
COHORT = HERE / "external" / "permutation" / "permutation.json"
TOLERANCES = (1e-6, 1e-5, 1e-4, 1e-3, 1e-2)
ARMS = ("stock", "patched")
VARIANTS = ("original", "duplicate")


def measure(row, arm, variant, tolerance):
    reading = row["versus_matpower"][arm][variant]
    comparable = all(row[key][variant]["status"] == "assessed" for key in ("matpower", arm))
    if reading is None and not comparable:
        return "unassessed"
    if not comparable or reading is None:
        raise ValueError(f"Inconsistent availability on {row['path']}, {arm}, {variant}")
    gaps = [reading[name] for name in ("max_vm_pu", "max_terminal_pu")]
    if any(not math.isfinite(x) or x < 0 for x in gaps):
        raise ValueError(f"Invalid measured maximum in {row['path']}")
    return "exceeds" if max(gaps) > tolerance else "within"


def export(cohort, stream):
    rows = cohort["cases"]
    if len({row["path"] for row in rows}) != len(rows):
        raise ValueError("Source appears more than once")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["tolerance_pu", "importer", "input", "within", "exceeds", "unassessed", "total"])
    for tolerance in TOLERANCES:
        for arm in ARMS:
            for variant in VARIANTS:
                decisions = [measure(row, arm, variant, tolerance) for row in rows]
                writer.writerow([tolerance, arm, variant, decisions.count("within"),
                                 decisions.count("exceeds"), decisions.count("unassessed"), len(rows)])


if __name__ == "__main__":
    export(json.loads(COHORT.read_bytes()), sys.stdout)
