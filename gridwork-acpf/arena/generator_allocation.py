"""Allocate solved bus generation to MATPOWER generator rows for result export.

The AC solution determines net generation at a controlled bus. If several
units share that bus, their individual powers need an allocation rule. This
module implements the bookkeeping convention in MATPOWER 8.0, pfsoln.m.
It reports allocation residuals and does not clip overloaded units.

Sources:
https://github.com/MATPOWER/matpower/blob/8.0/lib/pfsoln.m
https://github.com/MATPOWER/matpower/blob/8.0/lib/runpf.m

For a bus that Gridwork clamps on aggregate Q, the allocated rows describe
that aggregate solution. Individual-unit reactive-limit switching would
require a separate engine model.
"""

from collections import defaultdict
from math import fsum, inf, isfinite, isnan
from sys import float_info

METHOD = "MATPOWER 8.0 pfsoln bus-to-unit allocation"
SOURCE = "https://github.com/MATPOWER/matpower/blob/8.0/lib/pfsoln.m"


def _bus_id(value):
    if not isfinite(value) or int(value) != value:
        raise ValueError("bus ID must be an integer")
    return int(value)


def _reactive_allocations(generators, indices, total):
    minimum = [float(generators[i][4]) for i in indices]
    maximum = [float(generators[i][3]) for i in indices]
    for lo, hi in zip(minimum, maximum):
        if isnan(lo) or isnan(hi) or lo == inf or hi == -inf or lo > hi:
            raise ValueError("unsupported generator reactive limits")
    if len(indices) == 1:
        return [total]
    # pfsoln uses equal preliminary Q shares. Their absolute values add
    # to abs(total), the first term in its finite proxy for infinite bounds.
    proxy = abs(total) + fsum(abs(x) for x in minimum + maximum if isfinite(x))
    minimum = [-proxy if x == -inf else x for x in minimum]
    maximum = [proxy if x == inf else x for x in maximum]
    lower_sum = fsum(minimum)
    span = fsum(maximum) - lower_sum
    if abs(span) < 10 * float_info.epsilon:
        equal_violation = (total - lower_sum) / len(indices)
        return [q + equal_violation for q in minimum]
    fraction = (total - lower_sum) / (span + float_info.epsilon)
    return [qmin + fraction * (qmax - qmin) for qmin, qmax in zip(minimum, maximum)]


def allocate_generators(case, result):
    """Return modeled Pg/Qg arrays in original generator order, in MW/MVAr.

    Online Pg remains scheduled except at a REF bus, where the first online
    unit balances the bus. At input PQ buses online scheduled Q is retained.
    Online Q at input PV and REF buses follows pfsoln's range-based rule.
    Offline units and units connected to type-4 buses return zero power.
    Failure to reconcile a solved bus total raises ValueError.
    """
    if not result.get("converged"):
        raise ValueError("generator allocation requires a converged power flow")
    bus = case["bus"]
    generators = case["gen"]
    base = float(case["baseMVA"])
    if not isfinite(base) or base <= 0:
        raise ValueError("baseMVA must be positive and finite")
    bus_types = {}
    for row in bus:
        key = _bus_id(row[0])
        if row[1] not in (1, 2, 3, 4) or key in bus_types:
            raise ValueError("unknown bus type or duplicate input bus ID")
        bus_types[key] = int(row[1])
    ids = [_bus_id(x) for x in result["bus_ids"]]
    generation = result["generation_by_bus_mva"]
    if len(ids) != len(generation) or len(set(ids)) != len(ids) or set(ids) != set(bus_types):
        raise ValueError("solver bus generation IDs do not match the system")
    by_bus = defaultdict(list)
    pg = [0.0] * len(generators)
    qg = [0.0] * len(generators)
    for index, row in enumerate(generators):
        key = _bus_id(row[0])
        if key not in bus_types or len(row) < 8 or not isfinite(row[7]):
            raise ValueError("unsupported generator bus ID, status or row shape")
        if row[7] <= 0 or bus_types[key] == 4:
            continue
        if not (isfinite(row[1]) and isfinite(row[2])):
            raise ValueError("nonfinite online generation setpoint")
        pg[index], qg[index] = float(row[1]), float(row[2])
        by_bus[key].append(index)
    max_p_error = 0.0
    max_q_error = 0.0
    multi = []
    for key, pair in zip(ids, generation):
        if len(pair) != 2 or not all(isfinite(x) for x in pair):
            raise ValueError("nonfinite or incomplete solved generation")
        p, q = map(float, pair)
        indices = by_bus[key]
        kind = bus_types[key]
        if len(indices) > 1:
            multi.append(key)
        if kind == 3:
            if not indices:
                raise ValueError("reference bus has no online generator")
            pg[indices[0]] = p - fsum(pg[i] for i in indices[1:])
        if kind in (2, 3) and indices:
            for index, value in zip(indices, _reactive_allocations(generators, indices, q)):
                qg[index] = value
        dp = abs(fsum(pg[i] for i in indices) - p)
        dq = abs(fsum(qg[i] for i in indices) - q)
        if not (isfinite(dp) and isfinite(dq)):
            raise ValueError("nonfinite generator allocation")
        max_p_error = max(max_p_error, dp)
        max_q_error = max(max_q_error, dq)
        # Fixed PQ/active setpoints retain the small bus residual from Newton.
        tolerance = 1e-7 * base
        if max(dp, dq) > tolerance:
            raise ValueError(f"generator rows do not reproduce solved bus {key} "
                             f"(P error {dp:.6g} MW, Q error {dq:.6g} MVAr)")
    return {"pg_mw": pg, "qg_mvar": qg, "method": METHOD, "source": SOURCE,
            "modeled_dispatch": True, "multi_generator_bus_ids": sorted(multi),
            "max_bus_p_error_mw": max_p_error, "max_bus_q_error_mvar": max_q_error}
