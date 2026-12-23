"""Check the small held-out cases with an independently assembled complementarity system."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import root
from pypower.makeYbus import makeYbus

from experiment import LOADS, WIDTHS, arm, describe, scenario, solve
from audit import evaluate


def check(case):
    controls, meta = describe(case)
    reject = [k for k in ("conflicting_setpoints", "unsupported_q_bounds", "pv_without_online_generator",
                          "slack_without_online_generator") if meta[k]]
    if reject:
        return {"state": "unsupported", "reason": reject}
    base = case["baseMVA"]
    bus, gen, branch = [np.array(case[k], dtype=float) for k in ("bus", "gen", "branch")]
    if any(bus[:, 1] == 4) or len(meta["slack_bus_ids"]) != 1:
        return {"state": "unsupported", "reason": "independent path supports one slack, no isolated bus rows"}
    basic = solve(case, tolerance=1e-9, enforce_q_limits=False)
    if not basic["converged"]:
        return {"state": "basic_failed", "detail": basic["status"]}
    ids = bus[:, 0].astype(int)
    index = {i: j for j, i in enumerate(ids)}
    online = gen[:, 7] > 0
    gr = np.array([index[int(v)] for v in gen[online, 0]], dtype=int)
    pg, qg = [np.bincount(gr, weights=gen[online, k], minlength=len(bus)) for k in (1, 2)]
    free = np.flatnonzero(bus[:, 1] != 3)
    pq = np.flatnonzero(bus[:, 1] == 1)
    pv = np.flatnonzero(bus[:, 1] == 2)
    lo, hi, target = [np.array([controls[ids[i]][k] for i in pv]) for k in (1, 2, 3)]
    lo, hi = lo/base, hi/base
    bus[:, 0] = np.arange(len(ids))
    for end in (0, 1):
        branch[:, end] = [index[int(i)] for i in branch[:, end]]
    y, yf, yt = makeYbus(base, bus, branch)
    vm0 = np.array(basic["vm_pu"])
    va0 = np.deg2rad(basic["va_deg"])

    def phasors(x):
        va, vm = va0.copy(), vm0.copy()
        va[free], vm[free] = np.split(x, 2)
        return vm * np.exp(1j * va), vm

    def fun(x):
        v, vm = phasors(x)
        s = v * (y @ v).conj()
        q = s.imag[pv] + bus[pv, 3]/base
        vg = q - np.clip(q + target - vm[pv], lo, hi)
        return np.r_[s.real[free] + (bus[free, 2] - pg[free])/base,
                     s.imag[pq] + (bus[pq, 3] - qg[pq])/base, vg]

    x0 = np.r_[va0[free], vm0[free]]
    sol = root(fun, x0, method="hybr", options={"xtol": 1e-10, "maxfev": 10000})
    v, vm = phasors(sol.x)
    norm = float(np.max(np.abs(fun(sol.x))))
    out = {"state": "unresolved", "root_status": int(sol.status), "nfev": int(sol.nfev),
           "max_residual_pu": norm if np.isfinite(norm) else None}
    if not np.isfinite(norm) or norm > 1e-7 or min(vm) <= 0.:
        return out
    s = base * v * (y @ v).conj() + bus[:, 2] + 1j*bus[:, 3]
    sf = base * v[branch[:, 0].astype(int)] * (yf @ v).conj()
    st = base * v[branch[:, 1].astype(int)] * (yt @ v).conj()
    pairs = lambda a: np.column_stack((a.real, a.imag)).tolist()
    solved = {"bus_ids": ids.tolist(), "vm_pu": vm.tolist(), "va_deg": np.rad2deg(np.angle(v)).tolist(),
              "generation_by_bus_mva": pairs(s), "branch_from_mva": pairs(sf), "branch_to_mva": pairs(st)}
    audited = evaluate(case, solved, enforce_q_limits=True, tolerance=1e-6)
    out["audit"] = {"passed": audited["passed"], "max_errors": audited["max_errors"]}
    if not audited["passed"]:
        return out
    out["state"] = "audited_root"
    for name, release in (("freeze", False), ("release", True)):
        detail, result = arm(case, basic, controls, release)
        out[name] = {"status": detail["status"], "max_vm_difference_pu": None if result is None else
                     float(max(np.abs(np.asarray(result["vm_pu"]) - vm)))}
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = []
    for name in ("case24_ieee_rts", "case57", "case60nordic", "case89pegase"):
        source = json.loads((args.case_dir / (name+".json")).read_bytes())
        for load in LOADS:
            for width in WIDTHS:
                r = check(scenario(source, load, width))
                rows.append(dict(case=name, load=load, q_width=width, **r))
    args.out.write_text(json.dumps(rows, allow_nan=False, indent=1))
    print("Independent check:", dict(Counter(row["state"] for row in rows)))
    for row in rows:
        print("INDEPENDENT_ROW", json.dumps(row, separators=(",", ":"), allow_nan=False))
