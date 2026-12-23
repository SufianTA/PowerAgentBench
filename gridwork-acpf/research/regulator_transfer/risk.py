"""One-tangent forecast of AC voltage changes after simultaneous Q clamping."""
from pathlib import Path
import sys

import numpy as np
from scipy.sparse import bmat, diags
from scipy.sparse.linalg import MatrixRankWarning

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from solver import _linear, _network


def screen(case, basic):
    """Screen a supported MATPOWER case using only its basic AC solution."""
    if not basic.get("converged"):
        return {"status": "basic_unavailable"}
    try:
        return _predict(case, basic)
    except (KeyError, ValueError, RuntimeError, ArithmeticError, MatrixRankWarning) as exc:
        return {"status": "indeterminate", "reason": str(exc)}


def _predict(case, basic):
    bus, gen, branch = (np.asarray(case[k], dtype=float) for k in ("bus", "gen", "branch"))
    base = float(case["baseMVA"])
    ids = bus[:, 0].astype(int)
    labels = [int(x) for x in basic["bus_ids"]]
    if len(set(labels)) != len(labels) or set(labels) != set(ids):
        raise ValueError("basic and source bus identities differ")
    reorder = {label: i for i, label in enumerate(labels)}
    pos = np.asarray([reorder[k] for k in ids])
    vm = np.asarray(basic["vm_pu"])[pos]
    va = np.deg2rad(np.asarray(basic["va_deg"])[pos])
    index = {n: i for i, n in enumerate(ids)}
    live = bus[:, 1] != 4
    if not np.isfinite(vm[live]).all() or not np.isfinite(va[live]).all() or (vm[live] <= 0).any():
        raise ValueError("invalid energized voltage state")
    g = np.asarray([index[int(n)] for n in gen[:, 0]], dtype=int)
    on = (gen[:, 7] > 0) & live[g]
    lower, upper = (np.bincount(g[on], weights=gen[on, col], minlength=len(ids)) for col in (4, 3))
    has_gen = np.bincount(g[on], minlength=len(ids)) > 0
    regulator = (bus[:, 1] == 2) & has_gen
    target = vm.copy()
    seen = {}
    for i, vset in zip(g[on], gen[on, 5]):
        if not regulator[i]:
            continue
        if i in seen and abs(vset - seen[i]) > 1e-8:
            raise ValueError("incompatible setpoints at bus " + str(ids[i]))
        target[i] = seen[i] = vset
    if np.any(np.abs(vm[regulator] - target[regulator]) > 1e-6):
        raise ValueError("basic state does not hold source PV setpoints")
    f, t = (np.asarray([index[int(n)] for n in branch[:, k]], dtype=int) for k in (0, 1))
    online = (branch[:, 10] > 0) & live[f] & live[t]
    y, _ = _network(branch, f, t, online, (bus[:, 4] + 1j * bus[:, 5]) * live / base, len(ids))
    v = vm * np.exp(1j * va)
    injections = v * (y @ v).conj()
    q = injections.imag * base + bus[:, 3]
    high = regulator & (q > upper + 1e-9 * base)
    low = regulator & (q < lower - 1e-9 * base)
    clamped = high | low
    fixed = np.flatnonzero(clamped)
    needed = np.zeros(len(ids))
    needed[high] = (upper[high] - q[high]) / base
    needed[low] = (lower[low] - q[low]) / base
    out = {"status": "ok", "n_initial": int(len(fixed)), "any_limit": bool(len(fixed)),
           "multiple_limits": bool(len(fixed) >= 2), "first_order": False, "predicted_buses": [],
           "max_initial_excess_pu": float(max(abs(needed), default=0.)),
           "max_wrong_direction_pu": 0., "linear_solves": 0, "initial": []}
    if not len(fixed):
        return out
    free = np.flatnonzero(live & (bus[:, 1] != 3))
    pq = np.flatnonzero(live & ((bus[:, 1] == 1) | ((bus[:, 1] == 2) & ~has_gen) | clamped))
    # Differentiate V * conj(Y V) with respect to angle and log magnitude.
    coupling = diags(v) @ y.conj() @ diags(v.conj())
    dtheta = 1j * (diags(injections) - coupling)
    dlogv = diags(injections) + coupling
    jac = bmat([[dtheta[free][:, free].real, dlogv[free][:, pq].real],
                [dtheta[pq][:, free].imag, dlogv[pq][:, pq].imag]], format="csc")
    rhs = np.concatenate((np.zeros(len(free)), needed[pq]))
    change = _linear(jac, rhs)
    out["linear_solves"] = 1
    dvm = np.zeros(len(ids))
    dvm[pq] = vm[pq] * change[len(free):]
    for i in fixed:
        side = "upper" if high[i] else "lower"
        wrong = (vm[i] + dvm[i] - target[i]) * (1 if high[i] else -1)
        releasable = upper[i] - lower[i] > 1e-9 * base
        out["initial"].append({"bus": int(ids[i]), "side": side, "delta_vm_pu": float(dvm[i]),
                               "release_direction_pu": float(wrong), "releasable": bool(releasable)})
        if releasable:
            out["max_wrong_direction_pu"] = max(out["max_wrong_direction_pu"], float(wrong))
            if wrong > 1e-4:
                out["predicted_buses"].append(int(ids[i]))
    out["first_order"] = bool(out["predicted_buses"])
    return out
