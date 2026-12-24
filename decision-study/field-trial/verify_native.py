"""Compare every native case and report mismatches before exiting."""
import json
import math
from pathlib import Path
import sys


def validate(inputs, outputs):
    ids = [row["id"] for row in inputs]
    if len(ids) != len(set(ids)) or ids != [row["id"] for row in outputs]:
        raise ValueError("Missing, repeated or reordered records")
    rows = []
    for src, result in zip(inputs, outputs, strict=True):
        expected = src["reference"]
        row = {"id": src["id"], "python_status": expected["status"], "native_status": result["status"]}
        row["match"] = expected["status"] == result["status"]
        if row["match"] and expected["status"] == "ok":
            values = result["terminals"]
            if len(values) != 4 or any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
                raise ValueError("Malformed 4-terminal-component receipt")
            row["max_component_gap"] = max(abs(v-expected[k]) for v,k in zip(values,
                ("p_from_mw","q_from_mvar","p_to_mw","q_to_mvar"),strict=True))
            limit = src["network_input"]["limit_mva"]
            row["native_overload"] = max(math.hypot(*values[:2]),math.hypot(*values[2:])) > limit
            row["match"] = row["native_overload"] == expected["overload"] and row["max_component_gap"] <= 1e-4
        rows.append(row)
    return {"matched": sum(r["match"] for r in rows), "total": len(rows), "rows": rows}


if __name__ == "__main__":
    inputs, native, target = map(Path, sys.argv[1:])
    result = validate(json.loads(inputs.read_text()), json.loads(native.read_text()))
    target.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print("Native reference",result["matched"],"/",result["total"])
    for row in result["rows"]:
        if not row["match"]:
            print(row)
    raise SystemExit(result["matched"] != result["total"])
