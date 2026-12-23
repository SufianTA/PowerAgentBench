"""Compare two normalized power-flow outputs against an explicit identity map.

This grader uses only the Python standard library. It can consume outputs from
any engine that exports the documented fields.
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path

LIMITS = {"vm_pu":1e-7, "angle_deg":1e-5, "branch_terminal_pu":1e-6, "generation_pu":1e-6}


def _complex(row):
    if len(row) != 2:
        raise ValueError("Expected a [P,Q] pair")
    return complex(float(row[0]), float(row[1]))


def compare(reference, trial, mapping, base):
    """Grade two independent outputs under an externally supplied identity map."""
    if not reference.get("converged") or not trial.get("converged"):
        return {"passed":False, "reason":"unconverged",
                "reference_converged":bool(reference.get("converged")),
                "trial_converged":bool(trial.get("converged"))}
    try:
        bus_map = {int(k):int(v) for k,v in mapping["bus_map"].items()}
        links = mapping["branch_targets"]
        rb, tb = reference["bus_ids"], trial["bus_ids"]
        if not math.isfinite(base) or base <= 0:
            raise ValueError("Invalid system base")
        if (len(set(rb)) != len(rb) or len(set(tb)) != len(tb) or set(rb) != set(bus_map)
                or Counter(tb) != Counter(bus_map.values())):
            raise ValueError("Bus correspondence is incomplete or duplicated")
        for record in (reference,trial):
            for k in ("vm_pu","va_deg","generation_by_bus_mva"):
                if len(record[k]) != len(record["bus_ids"]):
                    raise ValueError(f"Unexpected {k} count")
            if len(record["branch_from_mva"]) != len(record["branch_to_mva"]):
                raise ValueError("Branch terminal count mismatch")
        if (len(links) != len(reference["branch_from_mva"]) or any(not targets for targets in links)
                or sorted(t for group in links for t in group) != list(range(len(trial["branch_from_mva"])))):
            raise ValueError("Circuit mapping is incomplete or duplicates a terminal")
        indices = {bus:i for i,bus in enumerate(tb)}
        worst = {k: {"error":0.0,"at":None} for k in LIMITS}
        def measure(name, value, entity):
            error = abs(value)
            if not math.isfinite(error):
                raise ValueError(f"Nonfinite {name} at {entity}")
            if worst[name]["at"] is None or error > worst[name]["error"]:
                worst[name] = {"error":float(error),"at":entity}
        for i, bus in enumerate(rb):
            j = indices[bus_map[bus]]
            measure("vm_pu", reference["vm_pu"][i] - trial["vm_pu"][j], int(bus))
            delta = trial["va_deg"][j] - reference["va_deg"][i] - mapping["angle_shift_deg"]
            measure("angle_deg", math.remainder(delta,360), int(bus))
            difference = _complex(reference["generation_by_bus_mva"][i]) - _complex(trial["generation_by_bus_mva"][j])
            measure("generation_pu",max(abs(difference.real),abs(difference.imag))/base,int(bus))
        for i, targets in enumerate(links):
            for name in ("branch_from_mva","branch_to_mva"):
                reference_s = _complex(reference[name][i])
                combined = sum(_complex(trial[name][j]) for j in targets)
                delta = reference_s - combined
                measure("branch_terminal_pu",max(abs(delta.real),abs(delta.imag))/base,
                        {"source_row":i,"target_rows":targets,"terminal":name})
        errors = [k for k in worst if worst[k]["error"] > LIMITS[k]]
        return {"passed":not errors,"failed_metrics":errors,"worst":worst}
    except (TypeError, ValueError, KeyError, IndexError, ArithmeticError) as exc:
        return {"passed":False, "reason":"invalid_evidence", "error":str(exc)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("transformed", type=Path)
    parser.add_argument("mapping", type=Path)
    parser.add_argument("--base-mva", type=float, required=True)
    args = parser.parse_args()
    try:
        first, second, mapping = [json.loads(p.read_text()) for p in (args.reference, args.transformed, args.mapping)]
        result = compare(first.get("solution", first), second.get("solution", second), mapping, args.base_mva)
    except (ValueError, OSError, AttributeError) as exc:
        result = {"passed": False, "reason": "invalid_evidence", "error": str(exc)}
    print(json.dumps(result, allow_nan=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
