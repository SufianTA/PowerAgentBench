"""Local runner for Gridwork AC power flow. Input uses MATPOWER v2 array columns."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from audit import evaluate
from solver import solve


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("case", help="MATPOWER array JSON or '-' for stdin")
    ap.add_argument("--profile", choices=("basic", "qlim"), default="basic")
    args = ap.parse_args()
    try:
        data = sys.stdin.buffer.read() if args.case == "-" else Path(args.case).read_bytes()
        case = json.loads(data)
        use_limits = args.profile == "qlim"
        solution = solve(case, tolerance=1e-8, max_iterations=50, enforce_q_limits=use_limits)
        audit = evaluate(case, solution, use_limits) if solution["converged"] else None
        output = {"format": "gridwork-acpf-result-v1", "input_sha256": hashlib.sha256(data).hexdigest(),
                  "solver_sha256": hashlib.sha256(Path(__file__).with_name("solver.py").read_bytes()).hexdigest(),
                  "profile": args.profile, "solution": solution, "audit": audit}
        print(json.dumps(output, allow_nan=False))
        return 0 if audit and audit["passed"] else 2
    except (ValueError, ArithmeticError, KeyError, IndexError, TypeError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
