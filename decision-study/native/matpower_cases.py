"""Exchange public benchmark inputs and compare the native Octave MATPOWER receipt."""
import argparse
import json
import math
from pathlib import Path

from oracle import build_suite, solve


FIELDS = ("p_from_mw", "q_from_mvar", "p_to_mw", "q_to_mvar")
POWER_TOLERANCE = 1e-4  # Absolute MW or MVAr, registered before reading native results.


def export_cases(path):
    records = []
    for number, group in enumerate(build_suite()):
        for role in ("base", "changed", "permuted"):
            case = group[role]
            checked = solve(case)
            records.append({
                "id": f"{group['network']}-{number}-{role}",
                "network_input": case,
                "expected": {name: float(checked[name]) for name in FIELDS},
                "overload": bool(checked["overload"]),
            })
    if not records:
        raise ValueError("The replay panel is empty")
    path.write_text(json.dumps(records, allow_nan=False), encoding="utf-8")


def compare(source, native, output):
    expected = json.loads(source.read_text(encoding="utf-8"))
    measured = json.loads(native.read_text(encoding="utf-8"))
    if len(expected) != len(measured):
        raise ValueError("Native output does not cover all exported rows")
    rows = []
    for ref, obs in zip(expected, measured, strict=True):
        if obs["id"] != ref["id"]:
            raise ValueError("Native result ID mismatch")
        row = {"id": ref["id"], "success": bool(obs["success"])}
        if row["success"]:
            values = obs["terminals"]
            if len(values) != 4 or not all(math.isfinite(x) for x in values):
                raise ValueError("Invalid native terminal vector")
            loading = max(math.hypot(*values[:2]), math.hypot(*values[2:]))
            limit = ref["network_input"]["limit_mva"]
            gap = max(abs(v-ref["expected"][k]) for v, k in zip(values, FIELDS, strict=True))
            row.update(native_terminals=values, worst_terminal_gap=gap,
                       native_margin_mva=loading-limit,
                       label_match=((loading > limit) == ref["overload"]),
                       pass_check=gap <= POWER_TOLERANCE and (loading > limit) == ref["overload"])
        rows.append(row)
    complete = all(r.get("pass_check", False) for r in rows)
    successful = [r["worst_terminal_gap"] for r in rows if r["success"]]
    report = {"matpower_revision":"1a828c7af590714499284e36ee9c81273388c594",
              "terminal_tolerance_mw_or_mvar":POWER_TOLERANCE,
              "case_count":len(rows), "cases_passed":sum(r.get("pass_check",False) for r in rows),
              "max_terminal_gap_mw_or_mvar":max(successful, default=None),"pass":complete,"rows":rows}
    output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n",encoding="utf-8")
    print({k:v for k,v in report.items() if k!="rows"})
    return complete


if __name__ == "__main__":
    cmd=argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("mode", choices=["export","compare"])
    cmd.add_argument("inputs", type=Path)
    cmd.add_argument("--native", type=Path)
    cmd.add_argument("--output", type=Path)
    args=cmd.parse_args()
    if args.mode=="export":
        export_cases(args.inputs)
    else:
        if args.native is None or args.output is None:
            cmd.error("compare requires --native and --output")
        raise SystemExit(0 if compare(args.inputs,args.native,args.output) else 1)
