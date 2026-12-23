"""A source-model discriminant independently characterizes every exact AC solution."""

import argparse
import cmath
from fractions import Fraction
import json
import math
from pathlib import Path

from runner import ROOT, bus, line, request, unit


BASE = 128
X = Fraction(1, 4)
B = Fraction(-1, 8)


def make_state(item):
    # All source coefficients are dyadic. Decimal roundoff enters only when the
    # exact Cartesian voltage is serialized using the public polar API.
    a = Fraction(item["a"])
    q_demand = Fraction(item["load_mvar"])
    p_from = -BASE * B / X
    q_from = BASE * (1 - a) / X
    q_to = BASE * (a * a + B * B - a) / X
    receiving = bus(211, 1, float(q_demand))
    receiving[2] = float(p_from)
    receiving[11:13] = [1.2, 0.1]
    case = {"version": "2", "baseMVA": BASE, "bus": [bus(101, 3), receiving],
            "gen": [unit(101, float(q_from))], "branch": [line(101, 211, float(X))]}
    case["gen"][0][1] = float(p_from)
    v = complex(a, B)
    solution = {
        "converged": True, "bus_ids": [101, 211], "vm_pu": [1, abs(v)],
        "va_deg": [0, math.degrees(cmath.phase(v))],
        "generation_by_bus_mva": [[float(p_from), float(q_from)], [0, 0]],
        "branch_from_mva": [[float(p_from), float(q_from)]],
        "branch_to_mva": [[float(-p_from), float(q_to)]],
    }
    discriminant = 1 - 4 * (B * B + q_demand * X / BASE)
    roots = [] if discriminant < 0 else [0.5 + s * math.sqrt(discriminant) / 2 for s in (-1, 1)]
    certificate = {
        "source_discriminant_exact": str(discriminant),
        "unique_exact_states": len(set(roots)),
        "cartesian_voltage_error_pu": min((abs(float(a) - r) for r in roots), default=None),
        "q_balance_mismatch_pu": float(abs(q_demand + q_to) / BASE),
    }
    return {"case": case, "solution": solution, "profile": "qlim",
            "tolerance": item["tolerance"]}, certificate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:18765")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    manifest = json.loads((ROOT / "fold_predictions.json").read_text(encoding="utf-8"))
    rows = []
    for item in manifest["rows"]:
        payload, certificate = make_state(item)
        status, report, digest = request(args.url, payload)
        row = dict(id=item["id"], expected=item["decision"], observed=report.get("decision"),
                   status=status, payload_sha256=digest, **certificate)
        row["matches"] = row["expected"] == row["observed"] and status == 200
        print("FOLD_ROW", json.dumps(row, separators=(",", ":")), flush=True)
        rows.append(dict(row, payload=payload, response=report))
    summary = {"total": len(rows), "agreement": sum(r["matches"] for r in rows)}
    print("FOLD_SUMMARY", json.dumps(summary), flush=True)
    args.out.write_text(json.dumps({"product_revision": args.revision, "summary": summary,
                                   "rows": rows}, indent=2, allow_nan=False), encoding="utf-8")
    return int(summary["total"] != summary["agreement"])


if __name__ == "__main__":
    raise SystemExit(main())
