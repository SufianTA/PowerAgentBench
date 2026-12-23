"""Run two AC profiles on pinned public MATPOWER 8.1 cases. These are independent local fixtures."""
import hashlib
import json
from pathlib import Path
import re
import urllib.request
import time

from audit import evaluate
from solver import solve

BLOBS = {
    "case9": "af12acf2bf6578362a0ad2d9a13bf2db518ee95e",
    "case14": "a67682c6654077a0dd71f0eab936de2ec830903d",
    "case118": "7c60c62743e570fbc142968874b14692338e26b6",
    "case_ACTIVSg2000": "26c5add5b09e3d24d16cef254932ac385a37ebcc"
}


def read_case(name):
    url = f"https://raw.githubusercontent.com/MATPOWER/matpower/8.1/data/{name}.m"
    with urllib.request.urlopen(url, timeout=60) as reply:
        raw = reply.read()
    if hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != BLOBS[name]:
        raise ValueError(f"Upstream blob changed: {name}")
    text = re.sub(r"%[^\n]*", "", raw.decode())
    case = {"version": "2", "baseMVA": float(re.search(r"mpc\.baseMVA\s*=\s*([\d.]+)", text)[1])}
    for key in ["bus", "gen", "branch"]:
        matrix = re.search(rf"mpc\.{key}\s*=\s*\[(.*?)\]", text, re.S)[1]
        case[key] = [[float(n) for n in row.split()] for row in matrix.split(";") if row.strip()]
    return case


def main():
    rows = []
    for name in BLOBS:
        case = read_case(name)
        for limited in [False, True]:
            start = time.perf_counter()
            result = solve(case, tolerance=1e-8, max_iterations=50, enforce_q_limits=limited)
            elapsed = time.perf_counter() - start
            audit = evaluate(case, result, limited) if result["converged"] else {}
            row = {"case": name, "input_git_blob": BLOBS[name], "q_limits": limited,
                   "elapsed_seconds": elapsed, "converged": result["converged"],
                   "status": result["status"], "iterations": result.get("iterations"),
                   "solver_residual_pu": result.get("residual_inf_pu"),
                   "verified": audit.get("passed", False), "max_errors": audit.get("max_errors")}
            rows.append(row)
            print(json.dumps(row, allow_nan=False), flush=True)
    Path("profile-results.json").write_text(json.dumps(rows, indent=2, allow_nan=False))
    if not all(r["verified"] for r in rows):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
