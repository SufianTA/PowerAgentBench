"""Run paired finite AC-control experiments on complete, evaluated MATPOWER cases."""
import argparse
from collections import defaultdict
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

import numpy as np
import scipy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from audit import evaluate
from solver import solve

MATPOWER_COMMIT = "e6191418d34535cd5001ad8ea8c6cdb76d157926"
DEVELOPMENT = ("case14", "case39", "case118")
HOLDOUT = ("case24_ieee_rts", "case57", "case300", "case60nordic", "case89pegase",
           "case_ACTIVSg200", "case145", "case1888rte")
LOADS = (0.80, 1.00, 1.15, 1.30)
WIDTHS = (1.0, 0.5)
NEWTON_BUDGET = 50
MASK_BUDGET = 25
SOLVE_TOL = 1e-9
AUDIT_TOL = 1e-6
MATERIAL_VM = 1e-4


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(data):
    return json.dumps(data, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def describe(case):
    """Validate controlled-bus semantics without silently restating source bus types."""
    types = {int(b[0]): int(b[1]) for b in case["bus"]}
    units = defaultdict(list)
    for i, gen in enumerate(case["gen"]):
        if gen[7] > 0:
            units[int(gen[0])].append(i)
    controls = {}
    conflicts = []
    bounds_errors = []
    for bus, indices in units.items():
        gens = [case["gen"][i] for i in indices]
        if types[bus] in (2, 3) and max(g[5] for g in gens) - min(g[5] for g in gens) > 1e-10:
            conflicts.append(bus)
        if types[bus] != 2:
            continue
        if any(g[3] is None or g[4] is None or not math.isfinite(g[3]) or not math.isfinite(g[4])
               or g[4] > g[3] for g in gens):
            bounds_errors.append(bus)
            continue
        controls[bus] = (indices, sum(g[4] for g in gens), sum(g[3] for g in gens), gens[0][5])
    details = {
        "bus_count": len(types), "branch_count": len(case["branch"]), "regulated_count": len(controls),
        "pq_with_online_generator": [k for k,t in types.items() if t == 1 and k in units],
        "pv_without_online_generator": [k for k,t in types.items() if t == 2 and k not in units],
        "slack_bus_ids": [k for k,t in types.items() if t == 3],
        "slack_without_online_generator": [k for k,t in types.items() if t == 3 and k not in units],
        "conflicting_setpoints": sorted(conflicts), "unsupported_q_bounds": sorted(bounds_errors),
        "zero_width_pv_buses": [k for k,(_,lo,hi,_) in controls.items() if lo == hi],
    }
    return controls, details


def scenario(source, load, width):
    case = deepcopy(source)
    for bus in case["bus"]:
        bus[2] *= load
        bus[3] *= load
    if width != 1.0:
        for g in case["gen"]:
            if g[7] > 0 and all(v is not None and math.isfinite(v) for v in (g[4],g[3])):
                center = 0.5 * (g[4] + g[3])
                half = 0.5 * (g[3] - g[4]) * width
                g[4], g[3] = center - half, center + half
    return case


def independent(case, state, controls, mask):
    audit = evaluate(case, state, enforce_q_limits=True, tolerance=AUDIT_TOL)
    q = {r["bus"]:r["qg_mvar"] for r in audit["generation_by_bus"]}
    v = dict(zip(state["bus_ids"], state["vm_pu"]))
    wrong = []
    bound = []
    gap = case["baseMVA"] * AUDIT_TOL
    for bus, (_, lo, hi, target) in controls.items():
        if q[bus] < lo-gap or q[bus] > hi+gap:
            bound.append(bus)
        if (v[bus] > target+AUDIT_TOL and abs(q[bus]-lo) > gap
                or v[bus] < target-AUDIT_TOL and abs(q[bus]-hi) > gap):
            wrong.append(bus)
    errors = audit["max_errors"]
    errors["fixed_pv_q_pu"] = max((abs(q[bus]-controls[bus][2 if side=="hi" else 1])
                                   /case["baseMVA"] for bus,side in mask.items()), default=0.)
    return {"passed": audit["passed"] and errors["fixed_pv_q_pu"] <= AUDIT_TOL, "electrical_passed": all(value <= AUDIT_TOL
            for key,value in errors.items() if key != "q_bound_pu"), "max_errors":errors,
            "wrong_direction_buses":wrong, "outside_q_bounds":bound}


def accepted(result):
    return int(result.get("iterations", 0))


def attempts(result):
    return accepted(result) + int(result.get("status") in ("singular_jacobian", "line_search_stalled"))


def project_case(case, state, controls, mask):
    projected = deepcopy(case)
    for b, vm, va in zip(projected["bus"], state["vm_pu"], state["va_deg"]):
        bus = int(b[0])
        b[7:9] = vm, va
        if bus in mask:
            indices,lo,hi,_ = controls[bus]
            b[1] = 1
            # All online units sit at their individual same-side bound.
            for idx in indices:
                unit = projected["gen"][idx]
                unit[2] = unit[3] if mask[bus] == "hi" else unit[4]
    return projected


def arm(case, basic, controls, release, newton_budget=NEWTON_BUDGET, mask_budget=MASK_BUDGET):
    """Start both treatments at the very same unconstrained result; change only release."""
    state = basic
    seen = {()}
    mask = {}
    trace = []
    spend = 0
    solves = 0
    bus_index = {int(b[0]):i for i,b in enumerate(case["bus"])}
    qeps = case["baseMVA"] * SOLVE_TOL
    def record(status):
        return {"status":status,"incremental_newton_updates":spend,
                "incremental_linear_solves":solves,"mask_solves":len(trace),"trace":trace,
                "final_mask":sorted((b,k) for b,k in mask.items()),
                "audit":independent(case,state,controls,mask) if status == "converged" else None}
    while True:
        additions = {}
        removals = []
        for bus, (_,lo,hi,target) in controls.items():
            i = bus_index[bus]
            q = state["generation_by_bus_mva"][i][1]
            vm = state["vm_pu"][i]
            if bus not in mask:
                if q > hi + qeps:
                    additions[bus] = "hi"
                elif q < lo - qeps:
                    additions[bus] = "lo"
            elif release and hi > lo + qeps and (
                mask[bus] == "hi" and vm > target + SOLVE_TOL or
                mask[bus] == "lo" and vm < target - SOLVE_TOL):
                removals.append(bus)
        if not additions and not removals:
            return record("converged"), state
        new_mask = {b:s for b,s in mask.items() if b not in removals}
        new_mask.update(additions)
        key = tuple(sorted(new_mask.items()))
        if key in seen:
            return record("active_set_cycle"), None
        if len(seen) >= mask_budget:
            return record("mask_budget"), None
        remaining = newton_budget - accepted(basic) - spend
        if remaining < 0:
            return record("iteration_limit"), None
        seen.add(key)
        mask = new_mask
        state = solve(project_case(case,state,controls,mask), tolerance=SOLVE_TOL,
                      max_iterations=remaining, enforce_q_limits=False)
        spend += accepted(state)
        solves += attempts(state)
        trace.append({"added":sorted(additions.items()),"released":sorted(removals),
                      "newton_updates":accepted(state),"status":state["status"]})
        if not state["converged"]:
            return record(state["status"]), None


def compare(case, a, b):
    live = [i for i,r in enumerate(case["bus"]) if r[1] != 4]
    vm = np.asarray(a["vm_pu"])[live]-np.asarray(b["vm_pu"])[live]
    radians = np.deg2rad(np.asarray(a["va_deg"])[live]-np.asarray(b["va_deg"])[live])
    peak = lambda v: float(np.max(np.abs(v), initial=0))
    max_terminal = max(peak(np.asarray(a[key])-np.asarray(b[key])) for key in
                       ("branch_from_mva", "branch_to_mva")) / case["baseMVA"]
    idx = int(np.argmax(np.abs(vm)))
    return {"max_vm_pu":peak(vm), "worst_vm_bus":int(case["bus"][live[idx]][0]),
            "max_angle_rad":peak(np.angle(np.exp(1j*radians))),"max_terminal_pq_pu":max_terminal}


def one(source, name, load, width, screen):
    controls, info = describe(source)
    row = {"case":name, "load":load,"q_width":width,"primary_label":None,"forecast":None,
           "freeze":None, "release":None,"difference":None,"basic":None}
    unsupported = [key for key in ("conflicting_setpoints","unsupported_q_bounds",
                   "pv_without_online_generator","slack_without_online_generator") if info[key]]
    if unsupported:
        return {**row, "status":"unsupported:" + ",".join(unsupported)}
    case = scenario(source,load,width)
    controls, _ = describe(case)
    row["case_sha256"] = digest(canonical(case))
    basic = solve(case,enforce_q_limits=False,tolerance=SOLVE_TOL,max_iterations=NEWTON_BUDGET)
    row["basic"] = {"status":basic["status"],"newton_updates":accepted(basic),
                    "linear_solves":attempts(basic),"residual_inf_pu":basic["residual_inf_pu"]}
    if not basic["converged"]:
        return {**row,"status":"basic_failed"}
    row["forecast"] = screen(case,basic)
    # Arm outputs are never arguments to the predictor.
    row["freeze"], frozen = arm(case,basic,controls,release=False)
    row["release"], released = arm(case,basic,controls,release=True)
    if frozen is None or released is None:
        return {**row,"status":"arm_failed"}
    row["difference"] = compare(case,frozen,released)
    if not row["freeze"]["audit"]["electrical_passed"] or not row["release"]["audit"]["passed"]:
        return {**row,"status":"ineligible_audit"}
    row["primary_label"] = row["difference"]["max_vm_pu"] > MATERIAL_VM
    return {**row,"status":"paired"}


def main():
    from risk import screen
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--partition",choices=("development","holdout"),required=True)
    p.add_argument("--case-dir",type=Path,required=True)
    p.add_argument("--matpower",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args = p.parse_args()
    case_list = DEVELOPMENT if args.partition == "development" else HOLDOUT
    revision = subprocess.check_output(["git","-C",str(args.matpower),"rev-parse","HEAD"],text=True).strip()
    if revision != MATPOWER_COMMIT:
        raise ValueError("Case checkout must match the locked MATPOWER release")
    rows = []
    sources = {}
    start = time.perf_counter()
    for name in case_list:
        raw = (args.case_dir / (name+".json")).read_bytes()
        source = json.loads(raw)
        details = describe(source)[1]
        sources[name] = {"source_sha256":digest((args.matpower/"data"/(name+".m")).read_bytes()),
                         "evaluated_json_sha256":digest(raw), **details}
        for load in LOADS:
            for width in WIDTHS:
                row = one(source,name,load,width,screen)
                rows.append(row)
                print(name,load,width,row["status"],row["primary_label"],flush=True)
    record = {"partition":args.partition, "matpower_commit":revision,"git_commit":os.getenv("GITHUB_SHA"),
              "sources":sources, "numpy":np.__version__, "scipy":scipy.__version__,
              "python":platform.python_version(),"elapsed_seconds":time.perf_counter()-start,"rows":rows}
    args.out.write_text(json.dumps(record,indent=1,allow_nan=False))
    print("Written",len(rows),"attempted scenarios to",args.out)


if __name__ == "__main__":
    main()
