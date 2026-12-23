"""Deterministic AC power-flow load sweep for balanced MATPOWER v2 cases."""
import hashlib
import json
import math
from numbers import Real

from audit import evaluate
from solver import solve

MAX_LOAD_POINTS = 32
WORST_COUNT = 5
VOLTAGE_MARGIN_TOLERANCE_PU = 1e-8
LOADING_TOLERANCE_PCT = 1e-6


def normalize_request(request):
    """Validate a sweep. Multipliers scale both PD and QD at every bus."""
    if not isinstance(request, dict) or not {"loads", "profiles"} <= set(request) <= {"loads","profiles","intervention"}:
        raise ValueError("Request requires loads and profiles with an optional intervention")
    loads, profiles = request["loads"], request["profiles"]
    if not isinstance(loads, (list, tuple)) or not 1 <= len(loads) <= MAX_LOAD_POINTS:
        raise ValueError(f"Expected 1 to {MAX_LOAD_POINTS} load multipliers")
    if any(isinstance(x, bool) or not isinstance(x, Real) or not math.isfinite(x)
           or not 0 <= x <= 3 for x in loads):
        raise ValueError("Load multipliers must be finite numbers between 0 and 3")
    if len(set(loads)) != len(loads):
        raise ValueError("Duplicate load multipliers")
    if not isinstance(profiles, (list, tuple)) or not 1 <= len(profiles) <= 2:
        raise ValueError("Expected one or two profiles")
    if any(p not in ("basic", "qlim") for p in profiles) or len(set(profiles)) != len(profiles):
        raise ValueError("Expected distinct basic or qlim profiles")
    settings = {"loads": [float(v) for v in loads], "profiles": list(profiles)}
    change = request.get("intervention")
    if change is not None:
        if not isinstance(change, dict) or set(change) != {"bus", "shunt_mvar"}:
            raise ValueError("An intervention requires exactly bus and shunt_mvar")
        bus, shunt = change["bus"], change["shunt_mvar"]
        if (isinstance(bus, bool) or not isinstance(bus, Real) or not math.isfinite(bus)
                or bus != int(bus) or abs(bus) >= 2**53):
            raise ValueError("Intervention bus must be a numeric integer identifier")
        if isinstance(shunt, bool) or not isinstance(shunt, Real) or not math.isfinite(shunt):
            raise ValueError("Nominal shunt MVAr must be a finite number")
        settings["intervention"] = {"bus": int(bus), "shunt_mvar": float(shunt)}
    return settings


def _json_ready(value):
    # Native MATPOWER cases can contain +/- infinity in generator limits.
    # PowerIO uses string tokens for these quantities in strict JSON.
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, dict):
        return {k: _json_ready(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_ready(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        if math.isnan(value):
            raise ValueError("Case contains NaN")
        return "inf" if value > 0 else "-inf"
    return value


def _read_case(case):
    if not isinstance(case, dict):
        raise ValueError("Expected a MATPOWER case object")
    try:
        used = {k: _json_ready(case[k]) for k in ("baseMVA", "bus", "gen", "branch")}
    except KeyError as exc:
        raise ValueError(f"Missing MATPOWER field {exc.args[0]}") from exc
    if "dcline" in case:
        used["dcline"] = _json_ready(case["dcline"])
    for name, width in (("bus", 13), ("gen", 8), ("branch", 11)):
        if not isinstance(used[name], list) or any(not isinstance(row, list) or len(row) < width
                                                  for row in used[name]):
            raise ValueError(f"{name} must be a row matrix with at least {width} columns")
    if not used["bus"]:
        raise ValueError("Expected at least one bus")
    for row in used["bus"]:
        lo, hi = float(row[12]), float(row[11])
        if not math.isfinite(lo) or not math.isfinite(hi) or hi < lo:
            raise ValueError("Voltage limits must be finite and ordered")
    for row in used["branch"]:
        rate = float(row[5])
        if not math.isfinite(rate) or rate < 0:
            raise ValueError("Branch RATE_A must be finite and nonnegative")
    canonical = json.dumps(used, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return used, hashlib.sha256(canonical.encode()).hexdigest()


def _voltage(case, result):
    entries = []
    for bus, magnitude in zip(case["bus"], result["vm_pu"]):
        if int(bus[1]) == 4:
            continue
        low, high = float(bus[12]), float(bus[11])
        entries.append({"bus": int(bus[0]), "vm_pu": magnitude, "vmin_pu": low,
                        "vmax_pu": high, "margin_pu": min(magnitude-low, high-magnitude)})
    if not entries:
        raise ValueError("No energized voltage observations")
    minimum = min(entries, key=lambda x: x["vm_pu"])
    maximum = max(entries, key=lambda x: x["vm_pu"])
    ordered = sorted(entries, key=lambda x: (x["margin_pu"], x["bus"]))
    return {"min_pu": minimum["vm_pu"], "min_bus": minimum["bus"],
            "max_pu": maximum["vm_pu"], "max_bus": maximum["bus"],
            "violation_count": sum(x["margin_pu"] < -VOLTAGE_MARGIN_TOLERANCE_PU for x in entries),
            "worst": ordered[:WORST_COUNT]}


def _thermal(case, result):
    active = {int(row[0]) for row in case["bus"] if int(row[1]) != 4}
    rated, unrated = [], 0
    for i, line in enumerate(case["branch"]):
        f, t = int(line[0]), int(line[1])
        if float(line[10]) <= 0 or f not in active or t not in active:
            continue
        rate = float(line[5])
        if rate == 0:
            unrated += 1
            continue
        sf, st = math.hypot(*result["branch_from_mva"][i]), math.hypot(*result["branch_to_mva"][i])
        loading = 100 * max(sf, st)/rate
        if not math.isfinite(loading):
            raise OverflowError("Thermal loading exceeds the numeric range")
        rated.append({"branch_index": i, "from_bus": f, "to_bus": t, "rate_mva": rate,
                      "from_mva": sf, "to_mva": st, "loading_pct": loading,
                      "limiting_end": "from" if sf >= st else "to"})
    rated.sort(key=lambda x: (-x["loading_pct"], x["branch_index"]))
    top = rated[0] if rated else {}
    return {"max_loading_pct": top.get("loading_pct"), "branch_index": top.get("branch_index"),
            "from_bus": top.get("from_bus"), "to_bus": top.get("to_bus"),
            "overload_count": sum(x["loading_pct"] > 100+LOADING_TOLERANCE_PCT for x in rated),
            "rated_count": len(rated), "unrated_count": unrated, "worst": rated[:WORST_COUNT]}


def _run(case, multiplier, profile):
    row = {"load_multiplier": multiplier, "profile": profile, "status": "solver_failed",
           "engineering_status": "unverified", "converged": False, "audit_passed": None,
           "iterations": None, "residual_inf_pu": None, "voltage": None, "thermal": None,
           "reactive_limited_bus_ids": [], "solver_status": None, "audit_max_errors": None,
           "error": None}
    use_limits = profile == "qlim"
    try:
        result = solve(case, tolerance=1e-8, max_iterations=50, enforce_q_limits=use_limits)
        row.update(solver_status=result["status"], converged=result["converged"],
                   iterations=result["iterations"], residual_inf_pu=result["residual_inf_pu"])
        if row["residual_inf_pu"] is not None and not math.isfinite(row["residual_inf_pu"]):
            row["residual_inf_pu"] = None
        if not result["converged"]:
            if result["status"] == "invalid_case":
                row["status"] = "input_error"
            row["error"] = result["message"]
            return row
        row["status"] = "audit_failed"
        audit = evaluate(case, result, enforce_q_limits=use_limits)
        row.update(audit_passed=audit["passed"], audit_max_errors=audit["max_errors"],
                   reactive_limited_bus_ids=result["reactive_limited_bus_ids"])
        if not audit["passed"]:
            row["error"] = "Independent power-balance or profile check exceeded tolerance"
            return row
        voltage, thermal = _voltage(case, result), _thermal(case, result)
        violated = bool(voltage["violation_count"] or thermal["overload_count"])
        row.update(status="verified", voltage=voltage, thermal=thermal,
                   engineering_status="limits_exceeded" if violated else "within_limits")
    except (ArithmeticError, ValueError, TypeError, KeyError, IndexError) as exc:
        row["error"] = str(exc)
        if row["status"] == "audit_failed":
            row["audit_passed"] = False
    return row


def _crossing(runs, profile):
    lower_unverified = []
    for row in sorted((r for r in runs if r["profile"] == profile), key=lambda r:r["load_multiplier"]):
        if row["status"] != "verified":
            lower_unverified.append(row["load_multiplier"])
        elif row["engineering_status"] == "limits_exceeded":
            return {"load_multiplier": row["load_multiplier"],
                    "voltage_violation_count": row["voltage"]["violation_count"],
                    "overload_count": row["thermal"]["overload_count"],
                    "lower_unverified_multipliers": lower_unverified}
    return None


def _sweep(case, settings):
    runs = []
    for load in settings["loads"]:
        # Preserve generation dispatch, shunt admittance, bus type, ratings,
        # topology and initial voltages. Only bus PD/QD change.
        buses = []
        for original in case["bus"]:
            changed = original.copy()
            changed[2], changed[3] = float(changed[2])*load, float(changed[3])*load
            buses.append(changed)
        scaled = {**case, "bus": buses}
        for profile in settings["profiles"]:
            runs.append(_run(scaled, load, profile))
    return runs


def _change_shunt(case, change):
    matches = [i for i, row in enumerate(case["bus"]) if int(row[0]) == change["bus"]]
    if len(matches) != 1 or int(case["bus"][matches[0]][1]) == 4:
        raise ValueError("Intervention requires a unique energized bus")
    index = matches[0]
    buses = case["bus"].copy()
    buses[index] = buses[index].copy()
    buses[index][5] = float(buses[index][5]) + change["shunt_mvar"]
    if not math.isfinite(buses[index][5]):
        raise ValueError("Combined shunt susceptance exceeds the numeric range")
    changed = {**case, "bus": buses}
    return changed


def _compare(a, b):
    row = {"load_multiplier": a["load_multiplier"], "profile": a["profile"],
           "baseline_status": a["status"], "intervention_status": b["status"],
           "comparable": False, "outcome": "unverified", "delta_min_voltage_pu": None,
           "delta_max_loading_pct": None, "delta_voltage_violations": None, "delta_overloads": None}
    if a["status"] != "verified" or b["status"] != "verified":
        return row
    flags = (a["engineering_status"] == "limits_exceeded", b["engineering_status"] == "limits_exceeded")
    labels = {(False, False): "within_limits", (True, False): "cleared",
              (True, True): "persisted", (False, True): "introduced"}
    row.update(comparable=True, outcome=labels[flags],
               delta_min_voltage_pu=b["voltage"]["min_pu"] - a["voltage"]["min_pu"],
               delta_voltage_violations=b["voltage"]["violation_count"] - a["voltage"]["violation_count"],
               delta_overloads=b["thermal"]["overload_count"] - a["thermal"]["overload_count"])
    before, after = a["thermal"]["max_loading_pct"], b["thermal"]["max_loading_pct"]
    if before is not None and after is not None:
        row["delta_max_loading_pct"] = after - before
    return row


def run_study(case, request):
    """Evaluate each load independently from the same case start and dispatch.

    First crossing means the lowest sampled load with a verified violation.
    A zero RATE_A excludes the branch from thermal checks. The optional shunt
    adds signed MVAr to MATPOWER BS at 1 pu. Actual MVAr scales with Vm squared.
    Positive adds capacitive injection. Delta metrics are intervention minus
    baseline. A failed or unaudited member of a pair makes its deltas unknown.
    """
    settings = normalize_request(request)
    case, digest = _read_case(case)
    change = settings.get("intervention")
    changed_case = _change_shunt(case, change) if change is not None else None
    runs = _sweep(case, settings)
    output = {"schema": "gridwork-study-v1", "case_sha256": digest, "request": settings,
              "runs": runs, "first_crossing": {p:_crossing(runs,p) for p in settings["profiles"]},
              "tolerances": {"voltage_margin_pu": VOLTAGE_MARGIN_TOLERANCE_PU,
                             "loading_pct": LOADING_TOLERANCE_PCT, "solve_pu": 1e-8,
                             "audit_pu": 1e-6}}
    if changed_case is not None:
        changed_runs = _sweep(changed_case, settings)
        output["intervention"] = {**change, "runs": changed_runs,
                                 "first_crossing": {p:_crossing(changed_runs,p) for p in settings["profiles"]},
                                 "comparison": [_compare(a, b) for a, b in zip(runs, changed_runs)]}
    return output
