"""Exchange public benchmark inputs and compare the native Octave MATPOWER receipt."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

from oracle import build_suite, solve


FIELDS = ("p_from_mw", "q_from_mvar", "p_to_mw", "q_to_mvar")
POWER_TOLERANCE = 1e-4  # Absolute MW or MVAr, registered before reading native results.
PUBLIC_INPUT_SHA256 = "853f5e365f224753cce9363b1e1a4382f69525096361cf324878cdc5a9dd0126"


def verify_public_inputs(records):
    if len(records) != 48 or len({row["id"] for row in records}) != 48:
        raise ValueError("Expected all 48 distinct public inputs")
    payload = [(row["id"], row["network_input"]) for row in records]
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if sha256(encoded).hexdigest() != PUBLIC_INPUT_SHA256:
        raise ValueError("Public input order or source data differs from the frozen panel")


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
    verify_public_inputs(records)
    path.write_text(json.dumps(records, allow_nan=False), encoding="utf-8")


def compare(source, native, output):
    expected = json.loads(source.read_text(encoding="utf-8"))
    measured = json.loads(native.read_text(encoding="utf-8"))
    verify_public_inputs(expected)
    if len(expected) != len(measured):
        raise ValueError("Native output does not cover all exported rows")
    rows = []
    for ref, obs in zip(expected, measured, strict=True):
        if obs["id"] != ref["id"]:
            raise ValueError("Native result ID mismatch")
        if type(obs["success"]) is not bool:
            raise ValueError("Native success must be a JSON boolean")
        row = {"id": ref["id"], "success": obs["success"]}
        if row["success"]:
            values = obs["terminals"]
            if len(values) != 4 or not all(type(x) in (float, int) and math.isfinite(x) for x in values):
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
