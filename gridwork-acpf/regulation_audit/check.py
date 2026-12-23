"""Independently assess an AC solution under a local PV regulation contract."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from audit import evaluate


def finite(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Expected a finite numeric value")
    return value


def reactive_bound(value, upper):
    if upper and value == "+inf":
        return math.inf
    if not upper and value == "-inf":
        return -math.inf
    return finite(value)


def bus_id(value):
    x = finite(value)
    if x != int(x) or abs(x) >= 2**53:
        raise ValueError("Invalid MATPOWER bus identity")
    return int(x)


def component_references(buses, branches):
    neighbors = {n: set() for n, row in buses.items() if row[1] != 4}
    if not neighbors:
        raise ValueError("No energized buses")
    for row in branches:
        f, t = bus_id(row[0]), bus_id(row[1])
        if f not in buses or t not in buses:
            raise ValueError("Branch endpoint absent from source buses")
        if row[10] <= 0:
            continue
        if f not in neighbors or t not in neighbors:
            raise ValueError("In-service branch attached to isolated bus")
        if complex(row[2], row[3]) == 0 or row[8] < 0:
            raise ValueError("Unsupported ideal branch or negative tap")
        neighbors[f].add(t)
        neighbors[t].add(f)
    remaining = set(neighbors)
    while remaining:
        stack = [remaining.pop()]
        references = 0
        while stack:
            u = stack.pop()
            references += buses[u][1] == 3
            fresh = neighbors[u] & remaining
            remaining.difference_update(fresh)
            stack.extend(fresh)
        if references != 1:
            raise ValueError("Each energized component requires exactly one fixed slack")


def inputs(case, result, tol):
    base = finite(case["baseMVA"])
    if base <= 0 or finite(tol) <= 0:
        raise ValueError("Positive system base and tolerance required")
    for key, width in [("bus", 9), ("gen", 8), ("branch", 11)]:
        for row in case[key]:
            if len(row) < width:
                raise ValueError(f"Incomplete source {key} row")
            for column, x in enumerate(row[:width]):
                if key == "gen" and column in (3, 4):
                    reactive_bound(x, upper=column == 3)
                else:
                    finite(x)
    source = {bus_id(b[0]): b for b in case["bus"]}
    if len(source) != len(case["bus"]) or any(b[1] not in (1, 2, 3, 4) for b in source.values()):
        raise ValueError("Duplicate source bus ID or unsupported bus type")
    # A source DC line changes nodal injections at both converters. The
    # AC-only terminal contract has no observations for those converters.
    dc_lines = case.get("dcline", [])
    if not isinstance(dc_lines, list):
        raise ValueError("MATPOWER dcline must be a matrix")
    for i, line in enumerate(dc_lines, 1):
        if not isinstance(line, list) or len(line) < 17:
            raise ValueError(f"Incomplete MATPOWER dcline row {i}: expected at least 17 columns")
        for col in (0, 1):
            if bus_id(line[col]) not in source:
                raise ValueError(f"Unknown bus in MATPOWER dcline row {i}")
        status = line[2]
        if type(status) not in (int, float) or status not in (0, 1):
            raise ValueError(f"Invalid MATPOWER dcline status at row {i}: expected 0 or 1")
        if status == 1:
            raise ValueError(f"Active MATPOWER dcline at row {i} needs DC converter terminal accounting")
    component_references(source, case["branch"])
    groups = defaultdict(list)
    for i, g in enumerate(case["gen"], 1):
        n = bus_id(g[0])
        if n not in source:
            raise ValueError(f"Generator row {i} references an unknown bus")
        if g[7] > 0:
            if reactive_bound(g[4], False) > reactive_bound(g[3], True) or source[n][1] == 4:
                raise ValueError(f"Invalid online generator bounds or bus at source row {i}")
            groups[n].append((i, g))
    for n, row in source.items():
        if row[1] in (2, 3):
            if not groups[n]:
                raise ValueError(f"Regulated bus {n} has no online generator")
            targets = [g[5] for _, g in groups[n]]
            if min(targets) <= 0 or max(targets) - min(targets) > tol:
                raise ValueError(f"Incompatible local generator voltage targets at bus {n}")
    ids = [bus_id(i) for i in result["bus_ids"]]
    if len(set(ids)) != len(ids) or set(ids) != set(source):
        raise ValueError("Duplicate, missing, or extra solution bus ID")
    index = {n: i for i, n in enumerate(ids)}
    ordered = {"bus_ids": list(source)}
    for key in ("vm_pu", "va_deg", "generation_by_bus_mva"):
        values = result[key]
        if len(values) != len(source):
            raise ValueError(f"Incomplete {key}")
        ordered[key] = [values[index[n]] for n in source]
    for i, (n, b) in enumerate(source.items()):
        vm, va = ordered["vm_pu"][i], ordered["va_deg"][i]
        if b[1] != 4:
            if finite(vm) <= 0:
                raise ValueError(f"Invalid voltage magnitude on bus {n}")
            finite(va)
        elif (vm is None) != (va is None):
            raise ValueError(f"Incomplete isolated-bus voltage on bus {n}")
    for key in ("branch_from_mva", "branch_to_mva"):
        ordered[key] = result[key]
        if len(ordered[key]) != len(case["branch"]):
            raise ValueError(f"Incomplete {key}")
    for key in ("branch_from_mva", "branch_to_mva", "generation_by_bus_mva"):
        for pair in ordered[key]:
            if len(pair) != 2:
                raise ValueError(f"Expected P and Q in {key}")
            finite(pair[0])
            finite(pair[1])
    return base, source, groups, ordered


def regulator(n, group, vm, q, reported, base, tol, profile):
    lo = math.fsum(reactive_bound(g[4], False) for _, g in group)
    hi = math.fsum(reactive_bound(g[3], True) for _, g in group)
    target = group[0][1][5]
    dv = vm - target
    # Distance in L-infinity to the union of three closed subsets of (V,Q/base).
    # Each value is the smallest simultaneous voltage and power tolerance
    # admitting that mode. This avoids ranking tiny voltage misses using huge Q gaps.
    outside = max(lo-q, q-hi, 0.0)/base
    mode_distances = {"target": max(abs(dv), outside)}
    if math.isfinite(lo):
        mode_distances["at_qmin"] = max(max(-dv, 0.0), abs(q-lo)/base)
    if math.isfinite(hi):
        mode_distances["at_qmax"] = max(max(dv, 0.0), abs(q-hi)/base)
    if profile == "basic":
        rule, residual, unit = "hold_voltage", abs(dv), "pu_voltage"
        mode_distances = {"target": abs(dv)}
    elif dv > tol and not math.isfinite(lo):
        rule, residual, unit = "above_target_without_qmin", abs(dv), "pu_voltage"
    elif dv < -tol and not math.isfinite(hi):
        rule, residual, unit = "below_target_without_qmax", abs(dv), "pu_voltage"
    elif dv > tol:
        rule, residual, unit = "upper_voltage_requires_qmin", abs(q-lo)/base, "pu_power"
    elif dv < -tol:
        rule, residual, unit = "lower_voltage_requires_qmax", abs(q-hi)/base, "pu_power"
    else:
        rule, residual, unit = "at_target_requires_q_in_bounds", outside, "pu_power"
    nearest = min(mode_distances, key=mode_distances.get)
    distance = mode_distances[nearest]
    return {"bus": n, "source_generator_rows_1based": [i for i, _ in group],
            "vm_pu": vm, "target_pu": target, "vm_minus_target_pu": dv,
            "q_reconstructed_mvar": q, "q_reported_mvar": reported,
            "qmin_mvar": lo if math.isfinite(lo) else "-inf",
            "qmax_mvar": hi if math.isfinite(hi) else "+inf", "rule": rule,
            "residual": residual, "residual_unit": unit, "nearest_admissible_mode": nearest,
            "control_distance_linf_pu": distance, "passes": distance <= tol}


def audit_state(case, result, profile="qlim", tolerance=1e-6):
    report = {"schema": "local-pv-audit/v1", "decision": "indeterminate", "profile": profile}
    try:
        if profile not in ("basic", "qlim"):
            raise ValueError("Expected basic or qlim control profile")
        if result.get("converged") is not True:
            raise ValueError("Converged state required")
        base, buses, groups, ordered = inputs(case, result, tolerance)
        # Core audit reconstructs complex terminal currents in source orientation.
        # Its aggregate control verdict is replaced here by independent per-PV witnesses.
        audit = evaluate(case, ordered, enforce_q_limits=False, tolerance=tolerance)
        errors = audit["max_errors"]
        q = {r["bus"]: r["qg_mvar"] for r in audit["generation_by_bus"]}
        pv, unowned = [], 0.0
        slack_vm_error = 0.0
        for i, (n, b) in enumerate(buses.items()):
            pg, qg = ordered["generation_by_bus_mva"][i]
            if not groups[n]:
                unowned = max(unowned, abs(pg)/base, abs(qg)/base)
            if b[1] == 2:
                pv.append(regulator(n, groups[n], ordered["vm_pu"][i], q[n], qg,
                                    base, tolerance, profile))
            if b[1] == 3:
                slack_vm_error = max(slack_vm_error, abs(ordered["vm_pu"][i] - groups[n][0][1][5]))
        witnesses = [r for r in pv if not r["passes"]]
        axes = {"scheduled_injections_pu": max(errors["p_balance_pu"], errors["q_balance_pu"]),
                "reported_generation_pu": max(errors["generation_pu"], unowned),
                "reported_terminal_powers_pu": errors["terminal_power_pu"],
                "slack_voltage_pu": slack_vm_error, "slack_angle_rad": errors["slack_angle_rad"]}
        failing = [name for name, error in axes.items() if error > tolerance]
        if witnesses:
            failing.append("local_pv_control")
        pv.sort(key=lambda r: (-r["control_distance_linf_pu"], r["bus"]))
        report.update(decision="inconsistent" if failing else "accepted", base_mva=base,
                      tolerance=tolerance, failing_checks=failing, max_residuals=axes,
                      pv_checked=len(pv), pv_violations=len(witnesses),
                      witnesses=[r for r in pv if not r["passes"]], pv_checks=pv)
    except (KeyError, TypeError, IndexError, ValueError, ArithmeticError, AttributeError) as exc:
        report["reason"] = str(exc)
    return report


def cli(case_path, solution_path, profile, tolerance):
    case_raw, solution_raw = case_path.read_bytes(), solution_path.read_bytes()
    digest = hashlib.sha256(case_raw).hexdigest()
    case, payload = json.loads(case_raw), json.loads(solution_raw)
    if not isinstance(payload, dict):
        raise ValueError("Expected a solution JSON object")
    declared = payload.get("input_sha256")
    if declared is not None and declared != digest:
        raise ValueError("Declared case SHA-256 disagrees with supplied case bytes")
    declared_profile = payload.get("profile")
    if profile and declared_profile and profile != declared_profile:
        raise ValueError("Declared result profile disagrees with requested profile")
    report = audit_state(case, payload.get("solution", payload),
                         profile or declared_profile, tolerance)
    report["input_sha256"] = digest
    report["solution_sha256"] = hashlib.sha256(solution_raw).hexdigest()
    report["input_pairing"] = "declared_hash_matched" if declared else "provided_by_caller"
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("solution", type=Path)
    parser.add_argument("--profile", choices=("qlim", "basic"))
    parser.add_argument("--tolerance", type=float, default=1e-6)
    args = parser.parse_args()
    try:
        output = cli(args.case, args.solution, args.profile, args.tolerance)
    except (OSError, ValueError, TypeError) as exc:
        output = {"decision": "indeterminate", "reason": str(exc)}
    print(json.dumps(output, indent=2, allow_nan=False))
    sys.exit({"accepted": 0, "inconsistent": 2, "indeterminate": 3}[output["decision"]])
