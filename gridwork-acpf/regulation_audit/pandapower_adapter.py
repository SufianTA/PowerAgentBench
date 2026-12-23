"""Prepare standard MATPOWER v2 input for pandapower's native AC converter."""
from copy import deepcopy
from math import fsum, isfinite


def _normalized_branches(case, buses):
    changed = []
    for i, branch in enumerate(case["branch"], 1):
        f, t = branch[:2]
        kv_from, kv_to = buses[f][9], buses[t][9]
        if branch[10] <= 0:
            continue
        if not all(isfinite(kv) and kv > 0 for kv in (kv_from, kv_to)):
            raise ValueError(f"Branch {i} requires positive finite nominal bus voltages")
        if kv_from >= kv_to:
            continue
        tap, phase = branch[8:10]
        if tap in (0, 1) and phase == 0:
            continue
        if not isfinite(tap) or tap <= 0 or branch[4] != 0 or phase != 0:
            raise ValueError(f"Branch {i}: reversed transformer outside the verified unshifted, uncharged model")
        if any(branch[key] != 0 for key in range(13, len(branch))):
            raise ValueError(f"Branch {i} contains solved or extended fields requiring separate transformation")
        branch[0], branch[1] = t, f
        branch[2] *= tap ** 2
        branch[3] *= tap ** 2
        branch[8] = 1 / tap
        if len(branch) >= 13:
            branch[11], branch[12] = -branch[12], -branch[11]
        changed.append(i)
    return changed


def _generator_groups(case, buses, aggregate_pv):
    groups = {}
    for i, gen in enumerate(case["gen"]):
        bus = gen[0]
        aggregate = aggregate_pv and gen[7] > 0 and buses[bus][1] == 2
        key = ("pv", bus) if aggregate else ("row", i)
        groups.setdefault(key, []).append(i)
    gen_rows = []
    source_rows = []
    for ids in groups.values():
        members = [case["gen"][i] for i in ids]
        row = members[0].copy()
        if len(members) > 1:
            if "gencost" in case:
                raise ValueError("PV aggregation with generator costs is unsupported; provide an AC-only case")
            if any(len(g) < 10 or any(type(v) not in (int, float) or not isfinite(v) for v in g[:10])
                   for g in members):
                raise ValueError("PV aggregation requires finite numeric generator fields and Q bounds")
            if any(g[5] != row[5] or g[5] <= 0 or g[4] > g[3]
                   or any(g[10:16]) or any(g[21:]) for g in members):
                raise ValueError("PV aggregation requires shared local targets, box Q limits and unsolved rows")
            for col in (1, 2, 3, 4, 6, 8, 9):
                row[col] = fsum(g[col] for g in members)
        gen_rows.append(row)
        source_rows.append([i + 1 for i in ids])
    return gen_rows, source_rows


def prepare_pandapower_case(case, *, normalize_taps=True, aggregate_pv=False):
    """Return a fresh native-conversion input and its 1-based source-row mapping.

    Input uses JSON-style MATPOWER bus/gen/branch row lists. Rows retain order,
    except when the caller explicitly enables bus-total PV aggregation. An
    unshifted, uncharged, off-nominal transformer encoded low-voltage-first
    is reversed into HV-first order with reciprocal tap and Z' = tap² Z.
    Restore original side order when reading native terminal results. Keep
    the original case for independent admission.

    Opt-in grouping requires an AC-only input without gencost and finite numeric
    generator fields including Q bounds. String infinity markers are unsupported.
    The grouping models one common local setpoint and summed online capability;
    individual machine Q dispatch and nonrectangular curves are outside its scope.
    """
    if any(name in case for name in ("branch_g", "branch_r_asym", "branch_x_asym",
                                     "branch_g_asym", "branch_b_asym", "dcline")):
        raise ValueError("Extended branch models require separate conversion")
    result = deepcopy(case)
    buses = {row[0]: row for row in case["bus"]}
    if len(buses) != len(case["bus"]):
        raise ValueError("Source bus IDs must be unique")
    changed = _normalized_branches(result, buses) if normalize_taps else []
    gen_rows, sources = _generator_groups(result, buses, aggregate_pv)
    result["gen"] = gen_rows
    return result, {"reoriented_branches_1based": changed, "source_generators_1based": sources}
