"""Sparse AC power flow for balanced MATPOWER v2 networks.

Positive branch powers enter the branch at the named terminal. Voltages use
per-unit magnitudes and degrees. Bus generation and branch powers use MW/MVAr.
"""
import warnings

import numpy as np
from scipy.sparse import bmat, coo_matrix, csr_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import MatrixRankWarning, spsolve

from audit import validate_dclines


class CaseError(ValueError):
    """Input cannot be interpreted under the supported network model."""


def _matrix(case, key, width):
    array = np.asarray(case[key], dtype=float)
    if array.size == 0:
        return np.empty((0, width))
    if array.ndim != 2 or array.shape[1] < width:
        raise CaseError(f"{key} requires at least {width} columns")
    fields = array[:, :width]
    valid = np.isfinite(fields)
    if key == "gen":
        valid[:, 3] |= np.isposinf(fields[:, 3])
        valid[:, 4] |= np.isneginf(fields[:, 4])
    if not valid.all():
        raise CaseError(f"{key} contains an invalid nonfinite value")
    return array


def _ids(values):
    if np.any(values != np.trunc(values)) or np.any(np.abs(values) >= 2**53):
        raise CaseError("bus labels must be exactly representable integers")
    return values.astype(np.int64)


def _lookup(values, mapping):
    return np.array([mapping[k] for k in _ids(values)], dtype=int)


def _sum_at(rows, values, n):
    return np.bincount(rows, weights=values, minlength=n)


def _network(branch, f, t, online, shunt, n):
    impedance = branch[:, 2] + 1j * branch[:, 3]
    if np.any(impedance[online] == 0):
        raise CaseError("in-service zero-impedance branch requires bus reduction")
    ratio = np.where(branch[:, 8] == 0, 1, branch[:, 8])
    if np.any(ratio[online] <= 0):
        raise CaseError("tap ratio must be positive")
    tap = np.where(online, ratio, 1.0) * np.exp(1j * np.deg2rad(branch[:, 9]))
    series = np.zeros(len(branch), dtype=complex)
    series[online] = 1 / impedance[online]
    end = series + 0.5j * branch[:, 4] * online
    ff, ft, tf, tt = end / abs(tap)**2, -series / tap.conj(), -series / tap, end
    rows = np.concatenate([f, f, t, t, np.arange(n)])
    cols = np.concatenate([f, t, f, t, np.arange(n)])
    values = np.concatenate([ff, ft, tf, tt, shunt])
    y = coo_matrix((values, (rows, cols)), shape=(n, n)).tocsr()
    y.eliminate_zeros()
    return y, (ff, ft, tf, tt)


def _linear(matrix, rhs):
    with warnings.catch_warnings():
        warnings.simplefilter("error", MatrixRankWarning)
        solution = spsolve(matrix, rhs)
    if not np.isfinite(solution).all():
        raise RuntimeError("nonfinite solution to linear system")
    return solution


def _dc_angles(branch, f, t, online, angles, free, specified, bus, base):
    if not len(free):
        return angles
    x = branch[online, 3]
    if np.any(x == 0):
        raise CaseError("DC initialization requires nonzero energized reactances")
    ratio = branch[online, 8]
    b = 1 / (x * np.where(ratio == 0, 1, ratio))
    src, dst = f[online], t[online]
    n = len(angles)
    lap = coo_matrix((np.concatenate([b, -b, -b, b]),
                      (np.concatenate([src, src, dst, dst]),
                       np.concatenate([src, dst, src, dst]))), shape=(n,n)).tocsr()
    shift = b * np.deg2rad(branch[online, 9])
    target = specified.real - bus[:, 4] / base + _sum_at(src, shift, n) - _sum_at(dst, shift, n)
    seed = angles.copy()
    seed[free] = 0.0
    try:
        seed[free] = _linear(lap[free][:, free].tocsc(), (target - lap @ seed)[free])
    except (MatrixRankWarning, RuntimeError) as exc:
        raise CaseError("DC initialization could not solve the reduced network") from exc
    return seed


def _mismatch(y, v, specified, free, pq):
    injections = v * (y @ v).conj()
    delta = specified - injections
    residual = np.concatenate([delta.real[free], delta.imag[pq]])
    return injections, residual, float(np.max(abs(residual), initial=0))


def _newton(y, specified, v, free, pq, tolerance, budget):
    # Unknowns are theta at non-reference buses and log Vm at PQ buses.
    trace = []
    entries = y.tocoo()
    for step in range(budget + 1):
        power, rhs, norm = _mismatch(y, v, specified, free, pq)
        trace.append(norm)
        if norm <= tolerance:
            return v, trace, "converged"
        if step == budget:
            break
        coupling = csr_matrix((v[entries.row] * (entries.data * v[entries.col]).conj(),
                               (entries.row, entries.col)), shape=y.shape)
        angle = 1j * (diags(power) - coupling)
        logvm = diags(power) + coupling
        jac = bmat([[angle[free][:, free].real, logvm[free][:, pq].real],
                    [angle[pq][:, free].imag, logvm[pq][:, pq].imag]], format="csc")
        try:
            change = _linear(jac, rhs)
        except (MatrixRankWarning, RuntimeError):
            return v, trace, "singular_jacobian"
        da, du = np.split(change, [len(free)])
        alpha = min(1 / max(1., np.max(abs(da), initial=0)),
                    0.5 / max(0.5, np.max(abs(du), initial=0)))
        for _ in range(18):
            trial = v.copy()
            trial[free] *= np.exp(1j * alpha * da)
            trial[pq] *= np.exp(alpha * du)
            if _mismatch(y, trial, specified, free, pq)[2] < norm:
                v = trial
                break
            alpha *= 0.5
        else:
            return v, trace, "line_search_stalled"
    return v, trace, "iteration_limit"


def _failure(status, message, history=()):
    return {"converged": False, "status": status, "message": message,
            "iterations": sum(len(h) - 1 for h in history),
            "residual_inf_pu": history[-1][-1] if history else None,
            "residual_history_pu": list(history)}


def solve(case, *, tolerance=1e-9, max_iterations=50, enforce_q_limits=False,
          initialization="case"):
    """Return JSON-ready results. Inputs are never mutated.

    'case' starts from supplied bus angles and magnitudes with regulator V
    targets applied. 'dc' replaces initial non-slack angles with a DC solve.
    Slack generator Q remains free. Optional Q bounds aggregate online units
    at each PV bus. Type-4 bus input voltages are retained.
    """
    try:
        return _solve(case, tolerance, max_iterations, enforce_q_limits, initialization)
    except (CaseError, KeyError, ValueError, TypeError, OverflowError) as exc:
        return _failure("invalid_case", str(exc))


def _solve(case, tol, max_iterations, enforce_limits, initialization):
    bus, gen, branch = (_matrix(case, k, w) for k, w in (("bus",9),("gen",8),("branch",11)))
    base = float(case["baseMVA"])
    if not np.isfinite(base) or base <= 0 or len(bus) == 0:
        raise CaseError("baseMVA must be positive and the bus matrix nonempty")
    if not np.isfinite(tol) or tol <= 0 or not isinstance(max_iterations, int) or max_iterations < 0:
        raise CaseError("invalid tolerance or iteration limit")
    if initialization not in ("case", "dc"):
        raise CaseError("initialization must be case or dc")
    ids = _ids(bus[:, 0])
    n = len(bus)
    by_id = {k:i for i,k in enumerate(ids)}
    if len(by_id) != n or not np.isin(bus[:, 1], [1,2,3,4]).all():
        raise CaseError("invalid bus type or duplicate identifier")
    validate_dclines(case, by_id)
    types = bus[:, 1].astype(int)
    live = types != 4
    f, t = _lookup(branch[:, 0], by_id), _lookup(branch[:, 1], by_id)
    g = _lookup(gen[:, 0], by_id)
    gen_on = (gen[:, 7] > 0) & live[g]
    online = (branch[:, 10] > 0) & live[f] & live[t]
    gr = g[gen_on]
    has_gen = np.bincount(gr, minlength=n) > 0
    types[(types == 2) & ~has_gen] = 1
    if not live.any() or np.any((types == 3) & ~has_gen):
        raise CaseError("missing energized buses or reference generator")
    graph = coo_matrix((np.ones(online.sum()), (f[online], t[online])), shape=(n,n))
    _, islands = connected_components(graph, directed=False)
    missing = np.setdiff1d(islands[live], islands[types == 3])
    if len(missing):
        affected = ids[live & np.isin(islands, missing)]
        return _failure("missing_reference", f"energized island lacks reference near bus {affected[0]}")
    y, (ff, ft, tf, tt) = _network(branch, f, t, online, (bus[:,4]+1j*bus[:,5])*live/base, n)
    load = bus[:,2] + 1j * bus[:,3]
    generation = _sum_at(gr, gen[gen_on, 1], n) + 1j * _sum_at(gr, gen[gen_on, 2], n)
    specified = (generation - load) / base
    if np.any(gen[gen_on, 3] < gen[gen_on, 4]):
        raise CaseError("generator Qmax is less than Qmin")
    qmax, qmin = _sum_at(gr, gen[gen_on, 3], n), _sum_at(gr, gen[gen_on, 4], n)
    target = bus[:, 7].copy()
    for i, setpoint in zip(gr, gen[gen_on, 5]):
        if types[i] in (2,3):
            target[i] = setpoint
    if np.any(target[live] <= 0):
        raise CaseError("energized voltage magnitudes must be positive")
    free = np.flatnonzero((types == 1) | (types == 2))
    reference_angle = np.deg2rad(bus[:, 8])
    if initialization == "dc":
        reference_angle = _dc_angles(branch, f, t, online, reference_angle, free, specified, bus, base)
    v = target * np.exp(1j * reference_angle)
    history, visited = [], set()
    budget = max_iterations
    bounds = np.zeros(n, dtype=np.int8)
    regulated = (types == 2)
    while True:
        key = bounds.tobytes()
        if key in visited:
            return _failure("active_set_cycle", "reactive control active set repeated", history)
        visited.add(key)
        pq = np.flatnonzero((types == 1) | (bounds != 0))
        v, trace, status = _newton(y, specified, v, free, pq, tol, budget)
        history.append(trace)
        budget -= len(trace) - 1
        if status != "converged":
            return _failure(status, "AC equations did not meet tolerance", history)
        actual = base * v * (y @ v).conj() + load
        excess = (actual.imag > qmax + base*tol) | (actual.imag < qmin - base*tol)
        clamp = regulated & (bounds == 0) & excess
        release = (qmax > qmin + base*tol) & (((bounds == 1) & (abs(v) > target + tol)) |
                                               ((bounds == -1) & (abs(v) < target - tol)))
        if not enforce_limits or not (clamp | release).any():
            break
        next_bounds = bounds.copy()
        next_bounds[clamp] = np.where(actual.imag[clamp] > qmax[clamp], 1, -1)
        next_bounds[release] = 0
        if next_bounds.tobytes() in visited:
            for i in np.flatnonzero(clamp | release):
                single = bounds.copy()
                single[i] = next_bounds[i]
                if single.tobytes() not in visited:
                    next_bounds = single
                    break
        restoring = (bounds != 0) & (next_bounds == 0)
        v[restoring] *= target[restoring] / abs(v[restoring])
        bounds = next_bounds
        fixed = bounds != 0
        fixed_q = np.where(bounds[fixed] == 1, qmax[fixed], qmin[fixed])
        specified.imag[fixed] = (fixed_q - load.imag[fixed]) / base
    sf = base * v[f] * (ff*v[f] + ft*v[t]).conj()
    st = base * v[t] * (tf*v[f] + tt*v[t]).conj()
    actual[~live] = 0
    def pairs(values):
        return np.column_stack((values.real, values.imag)).tolist()
    return {"converged": True, "status": "converged", "iterations": max_iterations - budget,
            "residual_inf_pu": history[-1][-1], "residual_history_pu": history,
            "initialization": initialization, "bus_ids": ids.tolist(),
            "vm_pu": abs(v).tolist(), "va_deg": np.rad2deg(np.angle(v)).tolist(),
            "branch_from_mva": pairs(sf), "branch_to_mva": pairs(st),
            "generation_by_bus_mva": pairs(actual),
            "reactive_limited_bus_ids": ids[bounds != 0].tolist(),
            "reactive_violation_bus_ids": ids[excess & has_gen].tolist()}
