"""Compare the sibling solver to Newton AC power flow in PYPOWER.

From gridwork-acpf, run:
  python -m pip install numpy==2.2.6 scipy==1.15.3 PYPOWER==5.1.19
  python benchmark.py --large --fetch --output benchmark_results.json
"""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import statistics
import time
import urllib.request
import warnings

import numpy as np
import scipy
from pypower.ppoption import ppoption
from pypower.runpf import runpf


SMALL = ["case4gs", "case6ww", "case9", "case14", "case24_ieee_rts",
         "case30", "case39", "case57", "case118", "case300"]
PEGASE = {
    "case1354pegase": "1b08b25a2f6c1d540d090009dfaff41ff2b05784a2d8d302a7ad695821557b89",
    "case2869pegase": "d205ccbc1c0386715393661d7bd6f1f879ebcdc5d6f0e3665fb0aaf2c4db0b64",
    "case9241pegase": "593a58ecddb5af509ff94410a6630f81021b48fa31da0694ff516acfa9ea5f3b",
    "case13659pegase": "6b4f7fec7a509db8291b0e3b2acefa0b164fdfc595085af9eda9634be65271dd",
}
ROOT_URL = "https://raw.githubusercontent.com/MATPOWER/matpower/8.1/data/"
LIMITS = {"vm_pu": 1e-6, "angle_deg": 1e-4, "terminal_mva": 1e-3, "residual_pu": 1e-8}
SCENARIOS = ["as_supplied", "flat", "flat_110pct_load"]


def get_case(name, cache, fetch):
    if name in SMALL:
        module = importlib.import_module("pypower." + name)
        return getattr(module, name)()
    path = cache / (name + ".m")
    if fetch and not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(ROOT_URL + path.name, timeout=90) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != PEGASE[name]:
            raise ValueError(f"Unexpected download for {name}")
        path.write_bytes(data)
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != PEGASE[name]:
        raise ValueError(f"Unexpected case bytes for {name}")
    source = re.sub(r"%[^\n]*", "", raw.decode("utf-8"))
    case = {"version": "2", "baseMVA": float(re.search(r"mpc\.baseMVA\s*=\s*([\d.]+)", source)[1])}
    for field in ["bus", "gen", "branch"]:
        block = re.search(rf"mpc\.{field}\s*=\s*\[(.*?)\]", source, re.S)[1]
        case[field] = np.array([[float(v) for v in row.split()] for row in block.split(";") if row.strip()])
    return case


def scenario(case, kind):
    case = deepcopy(case)
    if kind != "as_supplied":
        case["bus"][:, 7] = 1.0
        case["bus"][:, 8] = 0.0
    if kind == "flat_110pct_load":
        case["bus"][:, 2:4] *= 1.1
    return case


def maxabs(x):
    return float(np.max(np.abs(x), initial=0.0))


def verify(case, candidate, ref):
    ids = np.asarray(candidate["bus_ids"], dtype=int)
    expected = case["bus"][:, 0].astype(int)
    if set(ids) != set(expected) or len(ids) != len(expected):
        raise ValueError("Candidate bus IDs do not match input")
    lookup = {i: k for k, i in enumerate(ids)}
    order = [lookup[i] for i in expected]
    vm = np.asarray(candidate["vm_pu"])[order]
    va = np.asarray(candidate["va_deg"])[order]
    out_from = np.asarray(candidate["branch_from_mva"])
    out_to = np.asarray(candidate["branch_to_mva"])
    if out_from.ndim == 2 and out_from.shape[1] == 2:
        out_from = out_from[:, 0] + 1j * out_from[:, 1]
        out_to = out_to[:, 0] + 1j * out_to[:, 1]
    branch = case["branch"]
    bus = case["bus"]
    bus_row = {n: i for i, n in enumerate(expected)}
    from_row = np.array([bus_row[i] for i in branch[:, 0]])
    to_row = np.array([bus_row[i] for i in branch[:, 1]])
    voltage = vm * np.exp(1j * np.deg2rad(va))
    tap = np.where(branch[:, 8] == 0, 1., branch[:, 8]) * np.exp(1j * np.deg2rad(branch[:, 9]))
    series = branch[:, 10] / (branch[:, 2] + 1j * branch[:, 3])
    diagonal = series + 0.5j * branch[:, 4] * branch[:, 10]
    vf, vt = voltage[from_row], voltage[to_row]
    base = case["baseMVA"]
    sf = base * vf * np.conj(diagonal * vf / np.abs(tap)**2 - series * vt / np.conj(tap))
    st = base * vt * np.conj(diagonal * vt - series * vf / tap)
    residual = (bus[:, 2] + 1j * bus[:, 3]) + (bus[:, 4] - 1j * bus[:, 5]) * vm**2
    np.add.at(residual, from_row, sf)
    np.add.at(residual, to_row, st)
    gen = case["gen"][case["gen"][:, 7] > 0]
    np.add.at(residual, [bus_row[i] for i in gen[:, 0]], -(gen[:, 1] + 1j * gen[:, 2]))
    mask_p = np.isin(bus[:, 1], [1, 2])
    mask_q = bus[:, 1] == 1
    residual_pu = max(maxabs(residual.real[mask_p]), maxabs(residual.imag[mask_q])) / base
    if out_from.shape != sf.shape or out_to.shape != st.shape:
        raise ValueError("Candidate branch row count does not match input")
    if ref is None:
        pv_gen = gen[np.isin([bus[bus_row[g], 1] for g in gen[:, 0]], [2, 3])]
        regulated = [bus_row[g] for g in pv_gen[:, 0]]
        slack = bus[:, 1] == 3
        return {"residual_pu": residual_pu, "voltage_control_error_pu": maxabs(vm[regulated]-pv_gen[:, 5]),
                "slack_angle_error_deg": maxabs((va[slack]-bus[slack, 8]+180.) % 360.-180.)}, None
    if not np.array_equal(expected, ref["bus"][:, 0]):
        raise ValueError("Reference reordered bus rows")
    ref_from = ref["branch"][:, 13] + 1j * ref["branch"][:, 14]
    ref_to = ref["branch"][:, 15] + 1j * ref["branch"][:, 16]
    if np.iscomplexobj(out_from):
        ref_from_out, ref_to_out = ref_from, ref_to
    else:
        ref_from_out, ref_to_out = np.abs(ref_from), np.abs(ref_to)
    errors = {
        "vm_pu": maxabs(vm-ref["bus"][:, 7]),
        "angle_deg": maxabs((va-ref["bus"][:, 8]+180.) % 360.-180.),
        "terminal_mva": max(maxabs(sf-ref_from), maxabs(st-ref_to),
                            maxabs(out_from-ref_from_out), maxabs(out_to-ref_to_out)),
        "residual_pu": residual_pu,
    }
    return errors, all(np.isfinite(v) and v <= LIMITS[k] for k, v in errors.items())


def benchmark_case(solve, name, kind, case, supplied_start, repeats):
    options = ppoption(PF_ALG=1, PF_TOL=1e-9, PF_MAX_IT=50, ENFORCE_Q_LIMS=0, OUT_ALL=0, VERBOSE=0)
    row = {"case": name, "scenario": kind, "buses": len(case["bus"]), "branches": len(case["branch"])}
    initialization = "case" if kind == "as_supplied" else "dc"
    row["candidate_initialization"] = initialization
    row["reference_initialization"] = "case"
    times = {"candidate": [], "reference": []}
    outputs = {}
    for i in range(repeats):
        for engine in (times if i % 2 == 0 else reversed(times)):
            fixture = deepcopy(case)
            start = time.perf_counter()
            if engine == "candidate":
                outputs[engine] = solve(fixture, tolerance=1e-9, max_iterations=50,
                                        enforce_q_limits=False, initialization=initialization)
            else:
                outputs[engine] = runpf(fixture, options)
            times[engine].append((time.perf_counter()-start)*1000.)
    row["runtime_ms"] = times
    row["median_ms"] = {k: statistics.median(v) for k, v in times.items()}
    candidate = outputs["candidate"]
    ref, converged = outputs["reference"]
    row.update(candidate_converged=bool(candidate["converged"]), reference_converged=bool(converged),
               candidate_status=str(candidate["status"]), iterations=int(candidate["iterations"]))
    if row["candidate_converged"] and row["reference_converged"]:
        row["errors"], row["matched"] = verify(case, candidate, ref)
    elif row["candidate_converged"]:
        row["independent_equation_checks"], _ = verify(case, candidate, None)
        alternate = deepcopy(case)
        slack = np.flatnonzero(case["bus"][:, 1] == 3)
        if len(slack) == 1:
            alternate["bus"][:, 7:9] = supplied_start[:, 7:9]
            alternate["bus"][:, 8] += case["bus"][slack[0], 8] - supplied_start[slack[0], 8]
            alternate_ref, alt_converged = runpf(alternate, options)
            row["reference_from_supplied_start_converged"] = bool(alt_converged)
            if alt_converged:
                row["alternate_reference_errors"], row["alternate_reference_matched"] = verify(case, candidate, alternate_ref)
    else:
        row["candidate_message"] = candidate.get("message")
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solver-module", default="solver")
    parser.add_argument("--large", action="store_true")
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--cache", type=Path, default=Path(__file__).parent/"benchmark-inputs")
    parser.add_argument("--cases", nargs="+", choices=list(SMALL)+list(PEGASE))
    parser.add_argument("--scenarios", nargs="+", default=SCENARIOS, choices=SCENARIOS)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output", type=Path, default=Path("benchmark_results.json"))
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    solver = importlib.import_module(args.solver_module)
    result = {
        "reference": "PYPOWER runpf Newton polar, fixed voltage controls",
        "initialization_protocol": ("Both engines receive the same input arrays. The candidate requests a DC "
                                    "angle seed on flat cases. PYPOWER uses the supplied bus state. Rows named "
                                    "same_start denote the same input scenario, not identical first AC iterates."),
        "solver_module": args.solver_module, "started_utc": datetime.now(timezone.utc).isoformat(),
        "solver_source_sha256": hashlib.sha256(Path(solver.__file__).read_bytes()).hexdigest(),
        "platform": platform.platform(), "cpu": platform.processor(), "python": platform.python_version(),
        "numpy": np.__version__, "scipy": scipy.__version__, "pypower": importlib.metadata.version("PYPOWER"),
        "thread_environment": {k: os.getenv(k) for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS")},
        "tolerance": 1e-9, "iteration_cap": 50, "enforce_q_limits": False, "acceptance_limits": LIMITS,
        "timing_scope": "Full in-process solve including setup and outputs, excluding fixture copying, imports and loading. Alternating order; no warm-up.",
        "cases": [],
    }
    names = args.cases or (SMALL + (list(PEGASE) if args.large else []))
    result["sources"] = {name: ({"url": ROOT_URL+name+".m", "sha256": PEGASE[name]} if name in PEGASE
                                else {"module": "pypower."+name, "version": result["pypower"]}) for name in names}
    for name in names:
        original = get_case(name, args.cache, args.fetch)
        for tag in args.scenarios:
            try:
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("once")
                    row = benchmark_case(solver.solve, name, tag, scenario(original, tag), original["bus"], args.repeats)
                row["warnings"] = sorted(set(str(item.message) for item in caught))
            except Exception as exc:
                row = {"case": name, "scenario": tag, "error": repr(exc)}
            result["cases"].append(row)
            print(name, tag, row.get("error", row.get("matched", row.get("candidate_status"))), flush=True)
    rows = result["cases"]
    paired = [r for r in rows if "matched" in r]
    result["summary"] = {
        "total": len(rows), "candidate_converged": sum(r.get("candidate_converged", False) for r in rows),
        "reference_converged": sum(r.get("reference_converged", False) for r in rows),
        "both_converged": len(paired), "passed_all_tolerances": sum(r.get("matched", False) for r in rows),
        "alternate_reference_matches": sum(r.get("alternate_reference_matched", False) for r in rows),
        "both_unconverged": sum(r.get("candidate_converged") is False and
                                r.get("reference_converged") is False for r in rows),
        "errors": sum("error" in r for r in rows),
    }
    if paired:
        result["summary"]["maximum_errors_same_start"] = {
            metric: max(row["errors"][metric] for row in paired) for metric in LIMITS}
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(result["summary"])
    if any("error" in r or r.get("matched") is False or r.get("alternate_reference_matched") is False or
           r.get("independent_equation_checks", {}).get("residual_pu", 0) > LIMITS["residual_pu"] or
           (r.get("reference_converged") and not r.get("candidate_converged")) for r in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
