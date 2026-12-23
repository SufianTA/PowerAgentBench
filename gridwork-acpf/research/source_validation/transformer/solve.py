"""Solve and independently review a fixed-topology MATPOWER v2 JSON source."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
from importlib import metadata
import json
from math import isfinite
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if not (HERE / "measure.py").is_file():
    product = HERE.parents[2]
    sys.path.extend([str(product), str(product / "research/adapter_revision_trial/upstream")])

PROFILE = "basic"
TOLERANCE = 1e-6
PINS = {"numpy": "2.2.6", "scipy": "1.15.3", "pandas": "2.3.3",
        "pandapower": "3.5.6", "PYPOWER": "5.1.19"}


def json_observations(value, missing, path=""):
    """Retain unavailable readings as explicit JSON nulls and record their locations."""
    if isinstance(value, dict):
        return {k: json_observations(v, missing, f"{path}/{k}") for k, v in value.items()}
    if isinstance(value, list):
        return [json_observations(v, missing, f"{path}/{i}") for i, v in enumerate(value)]
    if isinstance(value, float) and not isfinite(value):
        missing.append({"path": path, "native_value": str(value)})
        return None
    return value


def collect_observations(result):
    missing = []
    cleaned = json_observations(result, missing)
    cleaned["missing_observations"].extend(missing)
    return cleaned


def strict_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate key in source JSON")
    return obj


def invalid_constant(value):
    raise ValueError(f"Invalid JSON number {value}")


def input_matrices(case):
    from transformer import prepare
    candidate, plan = prepare(case)
    # Power flow uses three matrices. prepare first checks every top-level field.
    # Standard ancillary metadata, including polynomial costs, is retained in the source.
    for row in case["bus"]:
        if len(row) != 13 or any(type(x) not in (float, int) or not isfinite(x) for x in row):
            raise ValueError("Expected 13 finite columns in each unsolved bus row")
    for row in case["gen"]:
        if not 10 <= len(row) <= 21:
            raise ValueError("Expected 10 to 21 standard columns in each unsolved generator row")
        for col, value in enumerate(row):
            if type(value) in (float, int) and isfinite(value):
                continue
            if (col in (3, 8) and value == "+inf") or (col in (4, 9) and value == "-inf"):
                continue
            raise ValueError(f"Invalid generator value in column {col + 1}")
    return candidate, plan


def shunt_observations(net, meters):
    """Capture raw native readings even if a missing reading prevents projection."""
    rows = []
    for spec in meters:
        idx = spec["index"]
        read = {}
        for source, key in (("p_mw", "native_p_mw"), ("q_mvar", "native_q_mvar")):
            try:
                value = float(net.res_shunt.at[idx, source])
            except (KeyError, TypeError, ValueError):
                value = float("nan")
            read[key] = value
        rows.append({**spec, **read})
    return rows


def solve(case_path, source_start):
    result = {"schema": "source-metered-acpf/v1", "profile": PROFILE,
              "initialization": "source" if source_start else "flat",
              "native_converged": None, "solution": None, "mappings": None,
              "series_terminals": None, "native_shunts": None, "missing_observations": []}
    stage = "source"
    try:
        raw = case_path.read_bytes()
        result["input_sha256"] = sha256(raw).hexdigest()
        case = json.loads(raw, object_pairs_hook=strict_object, parse_constant=invalid_constant)
        if not isinstance(case, dict):
            raise ValueError("Expected a MATPOWER JSON object")
        candidate, plan = input_matrices(case)
        result["flipped_rows"] = plan["flipped_rows"]
        stage = "environment"
        versions = {name: metadata.version(name) for name in PINS}
        result["versions"] = versions
        if versions != PINS:
            raise ValueError(f"Install the pinned versions in requirements.txt; found {versions}")

        import numpy as np
        from measure import from_ppc, pp, project
        from regulation_audit.check import audit_state
        from transformer import include_meters, install

        stage = "convert"
        ppc = {"version": "2", "baseMVA": candidate["baseMVA"],
               **{k: np.array(candidate[k], dtype=float) for k in ("bus", "gen", "branch")}}
        net = from_ppc(ppc, f_hz=60, validate_conversion=False)
        meters = install(net, plan)
        init = {"init": "flat"}
        if source_start:
            by_id = {row[0]: row for row in case["bus"]}
            ordered = [by_id[bus] for bus in net.bus.index]
            init = {"init": "auto", "init_vm_pu": np.array([r[7] for r in ordered]),
                    "init_va_degree": np.array([r[8] for r in ordered])}
        stage = "solve"
        try:
            pp.runpp(net, algorithm="nr", calculate_voltage_angles=True, numba=False,
                     lightsim2grid=False, trafo_model="pi", enforce_q_lims=False,
                     max_iteration=50, tolerance_mva=1e-9, **init)
        finally:
            result["native_converged"] = bool(net.converged)
        if not net.converged:
            raise ValueError("Native solver did not converge")

        stage = "project"
        state, result["mappings"] = project(case, net)
        result["series_terminals"] = {key: state[key] for key in ("branch_from_mva", "branch_to_mva")}
        result["native_shunts"] = shunt_observations(net, meters)
        result["solution"], result["native_shunts"] = include_meters(net, state, meters)
        result = collect_observations(result)
        stage = "review"
        report = audit_state(case, result["solution"], PROFILE, TOLERANCE)
        if result["missing_observations"]:
            report["decision"] = "indeterminate"
            report["missing_native_observations"] = True
            report.setdefault("reason", "Native observations unavailable; see missing_observations")
        result["audit"] = report
    except Exception as exc:
        result["audit"] = {"decision": "indeterminate", "profile": PROFILE,
                           "stage": stage, "reason": f"{type(exc).__name__}: {exc}"}
        result = collect_observations(result)
    result["decision"] = result["audit"]["decision"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, help="unsolved MATPOWER v2 case as JSON")
    parser.add_argument("-o", "--output", type=Path, help="write JSON report here (default: stdout)")
    parser.add_argument("--source-start", action="store_true", help="initialize with source VM and VA")
    args = parser.parse_args()
    if args.output and args.output.resolve() == args.case.resolve():
        parser.error("Source and output paths must differ")
    with redirect_stdout(sys.stderr):
        report = solve(args.case, args.source_start)
    raw = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(raw, encoding="utf-8")
    else:
        sys.stdout.write(raw)
    return {"accepted": 0, "inconsistent": 2, "indeterminate": 3}[report["decision"]]


if __name__ == "__main__":
    sys.exit(main())
