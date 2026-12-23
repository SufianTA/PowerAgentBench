"""Write a standalone v1 PowerArena-style candidate bundle for a MATPOWER-array JSON case."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

import pyarrow as pa

from replay import COLUMNS, normalize_bus_types, evaluate, export, project, solve


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, help="MATPOWER v2 matrices, in original source order")
    parser.add_argument("destination", type=Path, help="New output directory")
    parser.add_argument("--case-id", required=True, help="Case label used in the result run_id")
    parser.add_argument("--profile", choices=("pf-basic-v1", "pf-qlim-v1"), required=True)
    opts = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", opts.case_id):
        parser.error("case-id must contain letters, digits, underscores, or hyphens")
    if opts.destination.exists():
        parser.error("destination already exists")
    raw = opts.case.read_bytes()
    case = json.loads(raw)
    changes = normalize_bus_types(case)
    limited = opts.profile == "pf-qlim-v1"
    solved = solve(case, tolerance=1e-8, max_iterations=50, enforce_q_limits=limited)
    if not solved["converged"]:
        parser.exit(2, f"{solved['status']}: candidate did not converge\n")
    audit = evaluate(case, solved, limited)
    if not audit["passed"]:
        parser.exit(2, f"Candidate failed the local physics check: {audit['max_errors']}\n")
    if sum(b[1] == 3 for b in case["bus"]) != 1:
        parser.error("Single-slack system required for this export")
    rows, ids = project(opts.case_id, case, solved, audit)
    schemas = {key: pa.schema([(key, pa.string()), *((col, pa.float64()) for col in cols)])
               for key, cols in COLUMNS.items()}
    provenance = {"matpower_arrays_sha256": hashlib.sha256(raw).hexdigest(), "bus_type_changes": changes}
    run_id = f"{opts.case_id}.gridwork-acpf.{opts.profile}"
    opts.destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=opts.destination.parent) as tmp:
        staged = Path(tmp) / "bundle"
        export(staged, case, solved, audit, rows, ids, schemas, run_id, provenance)
        os.rename(staged, opts.destination)


if __name__ == "__main__":
    main()
