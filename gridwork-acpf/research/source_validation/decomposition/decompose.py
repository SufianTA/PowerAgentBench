"""Explain a pair of balanced MATPOWER v2 branch terminal exports, in source row order."""
import argparse
import cmath
import json
import math
from pathlib import Path


SCHEMA = "powergrid.terminal-decomposition.v1"
SIDES = ("from", "to")
UNITS = ("MW", "MVAr")


class Unavailable(ValueError):
    """A precondition for this local comparison is missing."""


def scalar(x, name):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise Unavailable(f"{name} must be a finite real number")
    return x


def bus_id(x):
    if scalar(x, "bus ID") < 1 or int(x) != x:
        raise Unavailable("expected a positive integer bus ID")
    return int(x)


def vector(obj, key, size=None):
    values = obj.get(key)
    if not isinstance(values, list) or (size is not None and len(values) != size):
        raise Unavailable(f"missing or incorrectly sized {key}")
    return values


def case_model(case):
    if not isinstance(case, dict) or str(case.get("version")) != "2":
        raise Unavailable("expected MATPOWER version 2")
    allowed = {"version", "baseMVA", "bus", "branch", "gen", "gencost", "bus_name", "gentype", "genfuel", "areas"}
    if set(case) - allowed:
        raise Unavailable("unmodeled source extensions: " + ", ".join(sorted(set(case) - allowed)))
    base = scalar(case.get("baseMVA"), "baseMVA")
    if base <= 0:
        raise Unavailable("baseMVA must be positive")
    bus_rows = vector(case, "bus")
    if any(not isinstance(row,list) or len(row)<13 or type(row[1]) not in (int,float)
           or row[1] not in (1,2,3,4) for row in bus_rows):
        raise Unavailable("expected standard MATPOWER bus rows and types")
    ids = [bus_id(row[0]) for row in bus_rows]
    isolated = {i for i,row in zip(ids,bus_rows) if row[1]==4}
    if not ids or len(set(ids)) != len(ids):
        raise Unavailable("expected unique source bus rows")
    buses = set(ids)
    branches = []
    for number, row in enumerate(vector(case, "branch"), 1):
        if not isinstance(row, list) or len(row) < 13:
            raise Unavailable(f"incomplete branch row {number}")
        start, end = map(bus_id, row[:2])
        r, x, b = (scalar(v, "branch impedance/charging") for v in row[2:5])
        tap, shift, status = (scalar(v, "branch tap/shift/status") for v in row[8:11])
        if start not in buses or end not in buses or tap < 0 or status not in (0, 1):
            raise Unavailable(f"unsupported endpoints, tap or status at branch row {number}")
        if status and (start in isolated or end in isolated):
            raise Unavailable(f"online branch row {number} touches a MATPOWER type-4 bus")
        if status and r == 0 and x == 0:
            raise Unavailable(f"online branch row {number} has zero impedance")
        if status:
            y = 1 / complex(r, x)
            ratio = cmath.rect(tap or 1.0, math.radians(shift))
            half = y + 0.5j * b
            coefficients = (half / abs(ratio)**2, -y / ratio.conjugate(), -y / ratio, half)
        else:
            coefficients = (0j,) * 4
        branches.append((start, end, coefficients))
    if not branches:
        raise Unavailable("no branch rows")
    return buses, branches, base


def read_state(state, buses, branches):
    if not isinstance(state, dict) or state.get("converged") is not True:
        raise Unavailable("a converged normalized state is required")
    ids = [bus_id(v) for v in vector(state, "bus_ids", len(buses))]
    if set(ids) != buses:
        raise Unavailable("bus IDs differ from the source")
    voltage = {}
    for i, vm, va in zip(ids, vector(state, "vm_pu", len(ids)), vector(state, "va_deg", len(ids))):
        if scalar(vm, "voltage magnitude") < 0:
            raise Unavailable("negative voltage magnitude")
        voltage[i] = cmath.rect(vm, math.radians(scalar(va, "voltage angle")))
    exported = []
    for side in SIDES:
        values = vector(state, "branch_" + side + "_mva", len(branches))
        if any(not isinstance(v, list) or len(v) != 2 for v in values):
            raise Unavailable("each terminal must provide ordered [MW, MVAr]")
        exported.append([complex(scalar(p, "MW"), scalar(q, "MVAr")) for p,q in values])
    return voltage, exported


def terminals(v, start, end, y, base):
    a, b = v[start], v[end]
    return (base * a * (y[0]*a + y[1]*b).conjugate(),
            base * b * (y[2]*a + y[3]*b).conjugate())


def decompose(case, left, right, threshold=0.001, rows=False, left_resolution=None, right_resolution=None):
    """Signed differences are left minus right. Counts and maxima are per P or Q scalar."""
    if scalar(threshold, "threshold") < 0:
        raise Unavailable("negative threshold")
    buses, branches, base = case_model(case)
    va, exports_a = read_state(left, buses, branches)
    vb, exports_b = read_state(right, buses, branches)
    keys = ("reported_gap", "state_term", "left_export_residual", "right_export_residual", "closure_error")
    maxima = dict.fromkeys(keys, 0.0)
    counts = dict.fromkeys(keys[:-1], 0)
    details = []
    peak = None
    for i, (start, end, y) in enumerate(branches):
        ha, hb = terminals(va, start, end, y, base), terminals(vb, start, end, y, base)
        for side in range(2):
            fa, fb = exports_a[side][i], exports_b[side][i]
            for coord, unit in zip(("real", "imag"), UNITS):
                f, g, h, j = [getattr(v, coord) for v in (fa, fb, ha[side], hb[side])]
                dg, dv, ea, eb = f-g, h-j, f-h, g-j
                vals = (dg, dv, ea, eb, dg - (dv + ea - eb))
                for k, x in zip(keys, vals):
                    scalar(x, "calculated "+k)
                    maxima[k] = max(maxima[k], abs(x))
                    if k in counts and abs(x) > threshold:
                        counts[k] += 1
                if rows or peak is None or abs(dg) > abs(peak["reported_gap"]):
                    record = {"row": i+1, "from_bus": start, "to_bus": end, "side": SIDES[side],
                              "unit": unit, **dict(zip(keys, vals))}
                    if peak is None or abs(dg) > abs(peak["reported_gap"]):
                        peak = record
                    if rows:
                        details.append(record)
    result = {"schema": SCHEMA, "status": "compared", "scope": "branch terminals only",
              "alignment": "normalized contract: both exports in source branch row order",
              "branches": len(branches), "components": 4*len(branches), "baseMVA": base,
              "threshold_MW_or_MVAr": threshold, "peak": peak, "max_abs": maxima,
              "counts_above_threshold": counts}
    if rows:
        result["component_rows"] = details
    if left_resolution is not None or right_resolution is not None:
        from precision import precision_review
        result["precision"] = {}
        for name, state, steps in (("left",left,left_resolution),("right",right,right_resolution)):
            if steps is not None:
                if len(steps)!=4:
                    raise Unavailable("expected VM, VA, P and Q rounding increments")
                result["precision"][name] = precision_review(case,state,*steps,threshold=threshold,rows=rows)
    return result


def add_precision_options(parser):
    for side in ("left","right"):
        parser.add_argument("--"+side+"-resolution", nargs=4, type=float,
                            metavar=("VM_PU","VA_DEG","P_MW","Q_MVAR"),
                            help="full nearest-rounding increments for the "+side+" export")


def unambiguous_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Unavailable("repeated JSON key: " + key)
        result[key] = value
    return result


def write_new(path, payload):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(payload)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for arg in ("case", "left", "right"):
        ap.add_argument(arg, type=Path)
    ap.add_argument("--rows", action="store_true", help="include every source branch component")
    ap.add_argument("--threshold", type=float, default=0.001, help="absolute MW or MVAr")
    ap.add_argument("--output", type=Path)
    add_precision_options(ap)
    args = ap.parse_args()
    try:
        docs = [json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=unambiguous_object) for p in (args.case, args.left, args.right)]
        report = decompose(*docs, threshold=args.threshold, rows=args.rows,
                           left_resolution=args.left_resolution, right_resolution=args.right_resolution)
    except (OSError, ArithmeticError, ValueError) as exc:
        report = {"schema": SCHEMA, "status": "unavailable", "reason": str(exc)}
    payload = json.dumps(report, indent=2, allow_nan=False)+"\n"
    if args.output:
        try:
            write_new(args.output, payload)
        except OSError as exc:
            ap.exit(2, f"cannot write report: {exc}\n")
    else:
        print(payload, end="")
    return 0 if report["status"] == "compared" else 2


if __name__ == "__main__":
    raise SystemExit(main())
