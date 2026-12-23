"""Compare two Gridwork run receipts for the identical case/profile.

Compares each end of each branch in original input order, so parallel lines
stay distinguishable. Generation is compared in aggregate at each bus.
"""
import argparse
import json
import math
from pathlib import Path


def compare(a, b, case):
    base = float(case["baseMVA"])
    if not math.isfinite(base) or base <= 0:
        raise ValueError("Invalid power base")
    if a["input_sha256"] != b["input_sha256"] or a["profile"] != b["profile"]:
        raise ValueError("Input bytes or scenario settings differ")
    metrics = {}
    def add(name, value):
        if not math.isfinite(value):
            raise ValueError("Non-finite comparison")
        metrics[name] = max(metrics.get(name, 0.0), abs(value))
    for run in (a, b):
        if not run["solution"]["converged"] or not run["audit"]["passed"]:
            raise ValueError("Both runs must have converged and passed local verification")
    sa, sb = a["solution"], b["solution"]
    expected = [int(row[0]) for row in case["bus"]]
    if sa["bus_ids"] != expected or sb["bus_ids"] != expected:
        raise ValueError("Bus identities or ordering differ")
    for i, bus in enumerate(case["bus"]):
        if int(bus[1]) == 4:
            continue
        add("vm_pu", sa["vm_pu"][i] - sb["vm_pu"][i])
        add("angle_rad", math.remainder(math.radians(sa["va_deg"][i] - sb["va_deg"][i]), 2*math.pi))
    for key in ("branch_from_mva", "branch_to_mva"):
        if any(len(s[key]) != len(case["branch"]) for s in (sa, sb)):
            raise ValueError("Branch count mismatch")
        for left, right in zip(sa[key], sb[key]):
            add("terminal_p_pu", (left[0]-right[0])/base)
            add("terminal_q_pu", (left[1]-right[1])/base)
    expected_gen = {int(g[0]) for g in case["gen"] if g[7] > 0} & {int(b[0]) for b in case["bus"] if int(b[1]) != 4}
    gens = []
    for run in (a, b):
        rows = run["audit"]["generation_by_bus"]
        mapping = {row["bus"]: row for row in rows}
        if set(mapping) != expected_gen or len(mapping) != len(rows):
            raise ValueError("Generator bus identities differ")
        gens.append(mapping)
    for i in expected_gen:
        for key in ("pg_mw", "qg_mvar"):
            add(key.split("_")[0] + "_pu", (gens[0][i][key] - gens[1][i][key])/base)
    return {"within_1e-4": all(v <= 1e-4 for v in metrics.values()), "max_errors": metrics}


if __name__ == "__main__":
    import hashlib
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("case", type=Path)
    ap.add_argument("first", type=Path)
    ap.add_argument("second", type=Path)
    args = ap.parse_args()
    raw = args.case.read_bytes()
    first, second = (json.loads(p.read_bytes()) for p in (args.first, args.second))
    if hashlib.sha256(raw).hexdigest() != first["input_sha256"]:
        ap.error("Case bytes differ from receipt")
    result = compare(first, second, json.loads(raw))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["within_1e-4"] else 2)
