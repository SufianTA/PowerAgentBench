"""Preserve source-side taps and local aggregate PV capability for a native AC load flow."""
from copy import deepcopy
from math import fsum, isfinite


def prepare(case, fix_taps=True, aggregate_pv=True):
    """Return a converted-input copy and row provenance for the local AC contract.

    Supports ordinary positive-ratio, unshifted, uncharged reversed transformers.
    Aggregation is only defined for in-service same-setpoint PV units with box Q
    limits. The returned generation mapping describes bus totals, not per-unit
    reactive dispatch. Costs and nonrectangular capability curves are unsupported.
    """
    if "gencost" in case:
        raise ValueError("Remove cost data explicitly before using the AC-only projection")
    converted = deepcopy(case)
    buses = {int(b[0]): b for b in case["bus"]}
    changed = []
    for i, b in enumerate(converted["branch"]):
        f, t = int(b[0]), int(b[1])
        if not fix_taps or b[10] <= 0 or buses[f][9] >= buses[t][9] or b[8] in (0, 1):
            continue
        ratio = b[8]
        if not isfinite(ratio) or ratio <= 0 or b[4] != 0 or b[9] != 0:
            raise ValueError("Reversed transformer outside the verified tap-only contract")
        b[0], b[1] = b[1], b[0]
        b[2] *= ratio ** 2
        b[3] *= ratio ** 2
        b[8] = 1 / ratio
        # Branch angle bounds use the source from-minus-to convention.
        if len(b) >= 13:
            b[11], b[12] = -b[12], -b[11]
        changed.append(i + 1)
    groups = {}
    for i, g in enumerate(case["gen"]):
        bus = int(g[0])
        key = ("pv", bus) if aggregate_pv and g[7] > 0 and buses[bus][1] == 2 else ("row", i)
        groups.setdefault(key, []).append(i)
    new_gens = []
    source_rows = []
    for indices in groups.values():
        z = deepcopy(case["gen"][indices[0]])
        if len(indices) > 1:
            members = [case["gen"][i] for i in indices]
            if any(g[5] != z[5] or g[5] <= 0 or g[4] > g[3] or any(g[10:16]) for g in members):
                raise ValueError("Unsupported colocated PV target or capability curve")
            for c in (1, 2, 3, 4, 6, 8, 9):
                z[c] = fsum(g[c] for g in members)
        new_gens.append(z)
        source_rows.append([i + 1 for i in indices])
    converted["gen"] = new_gens
    return converted, {"reoriented_branches_1based": changed, "source_generators_1based": source_rows}
