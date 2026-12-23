"""Exact release boundary and an independent circuit-level test for a lossless three-bus family."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def boundaries(d, c, a):
    """Injection at B at which the upper-bound bus A first reaches its setpoint."""
    linear = a * (1.0 + d / c)
    return linear, linear * (1.0 + a / c)


def guarded_boundaries(h, d, c, a, deadband):
    """Crossings for an allowed A voltage excess in the tangent and frozen models."""
    linear, _ = boundaries(d, c, a)
    determinant = h * d + h * c + d * c
    t = 1.0 + deadband
    u = ((h + c) * t - h + a / t) / c
    return linear + deadband * determinant / c, u * (d * (u - 1.0) + c * (u - t))


def injections(va, vb, h, d, c):
    """Compute power into all three lossless branches from phasors and series reactances."""
    voltage = [1.0 + 0j, complex(va), complex(vb)]
    powers = [0j, 0j, 0j]
    for i, k, susceptance in ((0, 1, h), (0, 2, d), (1, 2, c)):
        current = (voltage[i] - voltage[k]) / complex(0.0, 1.0 / susceptance)
        powers[i] += voltage[i] * current.conjugate()
        powers[k] -= voltage[k] * current.conjugate()
    return powers[1].imag, powers[2].imag


def solve(h, d, c, a, b, a_regulates=False, b_regulates=False):
    """Solve the indicated control mask by Newton with numerical derivatives."""
    def residual(x, y):
        qa, qb = injections(x, y, h, d, c)
        return (x - 1.0 if a_regulates else qa + a,
                y - 1.0 if b_regulates else qb - b)

    x = y = 1.0
    delta = 1e-5
    for _ in range(21):
        f, g = residual(x, y)
        if max(abs(f), abs(g)) < 2e-13:
            return x, y, *injections(x, y, h, d, c)
        left, right = residual(x - delta, y), residual(x + delta, y)
        down, up = residual(x, y - delta), residual(x, y + delta)
        j11, j21 = ((r - l) / (2 * delta) for l, r in zip(left, right))
        j12, j22 = ((u - s) / (2 * delta) for s, u in zip(down, up))
        det = j11 * j22 - j12 * j21
        if abs(det) < 1e-14:
            raise ArithmeticError("singular finite-difference Jacobian")
        x, y = x - (j22 * f - j12 * g) / det, y - (j11 * g - j21 * f) / det
    raise ArithmeticError("Newton budget exhausted")


def observed_boundary(h, d, c, a):
    """Bracket a frozen voltage crossing without using the analytical expression."""
    lo, hi = 0.0, 10.0 * a
    if not (solve(h, d, c, a, lo)[0] < 1.0 < solve(h, d, c, a, hi)[0]):
        raise ArithmeticError("crossing outside numerical bracket")
    for _ in range(48):
        mid = (lo + hi) / 2
        if solve(h, d, c, a, mid)[0] > 1.0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def admissible_solutions(h, d, c, a, b, tol=1e-9):
    """Enumerate four upper-A/lower-B control masks, grading Q and V independently."""
    solutions = []
    for ar, br in ((False, False), (True, False), (False, True), (True, True)):
        va, vb, qa, qb = solve(h, d, c, a, b, ar, br)
        a_valid = qa <= -a + tol if ar else va <= 1.0 + tol
        b_valid = qb >= b - tol if br else vb >= 1.0 - tol
        if a_valid and b_valid:
            solutions.append((ar, br, va, vb, qa, qb))
    return solutions


def matpower_case(h, d, c, a, b):
    """Finite generator limits realized by fixed signed loads on a 100 MVA base."""
    base = 100.0
    return {
        "version": "2", "baseMVA": base,
        "bus": [
            [1, 3, 0, 0, 0, 0, 1, 1, 0, 230, 1, 1.1, 0.9],
            [2, 2, 25, 100, 0, 0, 1, 1, 0, 230, 1, 1.1, 0.9],
            [3, 2, 25, -100, 0, 0, 1, 1, 0, 230, 1, 1.1, 0.9],
        ],
        "gen": [
            [1, 0, 0, 500, -500, 1, base, 1, 200, -200],
            [2, 25, 100, 100 - base * a, -200, 1, base, 1, 200, 0],
            [3, 25, -100, 200, -100 + base * b, 1, base, 1, 200, 0],
        ],
        "branch": [[f, t, 0, 1 / s, 0, 200, 200, 200, 0, 0, 1, -360, 360]
                   for f, t, s in ((1, 2, h), (1, 3, d), (2, 3, c))],
    }


def run_sweep():
    groups, points = [], []
    for h in (5.0, 10.0, 20.0):
        for d in (7.0, 10.0, 12.0):
            for c in (4.0, 10.0, 20.0):
                for a in (0.05, 0.1, 0.2):
                    linear, exact = boundaries(d, c, a)
                    guarded_linear, guarded_exact = guarded_boundaries(h, d, c, a, 1e-4)
                    numerical = observed_boundary(h, d, c, a)
                    groups.append(dict(h=h, d=d, c=c, a=a, linear=linear,
                                       exact=exact, numerical=numerical,
                                       guarded_linear=guarded_linear, guarded_exact=guarded_exact))
                    levels = {"below": .9 * linear, "at_linear": linear,
                              "between": (linear + exact) / 2, "at_exact": exact,
                              "above": 1.1 * exact}
                    for level, b in levels.items():
                        va, vb, qa, qb = solve(h, d, c, a, b)
                        solutions = admissible_solutions(h, d, c, a, b)
                        frozen_error = max(abs(qa + a), abs(qb - b))
                        if level == "at_exact":
                            assert {(s[0], s[1]) for s in solutions} == {(False, False), (True, False)}
                            assert math.isclose(solutions[0][2], solutions[1][2], abs_tol=2e-10)
                            assert math.isclose(solutions[0][3], solutions[1][3], abs_tol=2e-10)
                        else:
                            assert len(solutions) == 1
                            assert solutions[0][0] == (b > exact)
                        assert min(va, vb) > .9 and max(va, vb) < 1.1
                        assert vb > 1.0 and min(s[3] for s in solutions) > 1.0
                        assert (va > 1.0001) == (b > guarded_exact)
                        assert all(-3 <= s[4] <= -a + 1e-9 and b - 1e-9 <= s[5] <= 3
                                   for s in solutions)
                        points.append(dict(h=h, d=d, c=c, a=a, b=b, level=level,
                                           frozen_va=va, frozen_vb=vb, frozen_q_error=frozen_error,
                                           a_releases=va > 1 + 1e-9, linear_flags=b > linear,
                                           guarded_linear_flags=b > guarded_linear,
                                           frozen_a_exceeds_deadband=va > 1.0001,
                                           valid_masks=len(solutions)))
    strict = [p for p in points if p["level"] != "at_exact"]
    paired = []
    for c in (4.0, 20.0):
        sols = admissible_solutions(10, 10, c, .1, .25)
        va, vb, *_ = solve(10, 10, c, .1, .25)
        paired.append(dict(c=c, b=.25, h=10, d=10, a=.1,
                           frozen_va=va, frozen_vb=vb, a_regulates=sols[0][0],
                           accepted_va=sols[0][2], accepted_vb=sols[0][3]))
    summary = {
        "parameter_groups": len(groups), "states": len(points), "strict_states": len(strict),
        "strict_observed_releases": sum(p["a_releases"] for p in strict),
        "strict_linear_false_positives": sum(p["linear_flags"] and not p["a_releases"] for p in strict),
        "strict_linear_false_negatives": sum(not p["linear_flags"] and p["a_releases"] for p in strict),
        "all_guarded_linear_false_positives_vs_voltage_deadband": sum(
            p["guarded_linear_flags"] and not p["frozen_a_exceeds_deadband"] for p in points),
        "all_guarded_linear_false_negatives_vs_voltage_deadband": sum(
            not p["guarded_linear_flags"] and p["frozen_a_exceeds_deadband"] for p in points),
        "max_boundary_error_pu_q": max(abs(g["exact"] - g["numerical"]) for g in groups),
        "max_frozen_power_error_pu_q": max(p["frozen_q_error"] for p in points),
        "control_pair": paired,
    }
    if summary["max_boundary_error_pu_q"] > 1e-10:
        raise ArithmeticError("independent voltage crossing disagrees with the analytical threshold")
    return {"summary": summary, "groups": groups, "points": points}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write all parameters, predicted thresholds and solved voltages")
    parser.add_argument("--cases", type=Path, help="export the matched pair as MATPOWER v2 JSON and expected results")
    args = parser.parse_args()
    result = run_sweep()
    if args.cases:
        args.cases.mkdir(parents=True, exist_ok=True)
        for row in result["summary"]["control_pair"]:
            case = matpower_case(row["h"], row["d"], row["c"], row["a"], row["b"])
            raw = (json.dumps(case, indent=2, allow_nan=False) + "\n").encode()
            path = args.cases / f"case3_c{row['c']:g}.json"
            path.write_bytes(raw)
            print(f"{path.name}  sha256 {hashlib.sha256(raw).hexdigest()}")
        (args.cases / "expected.json").write_text(json.dumps(result["summary"]["control_pair"], indent=2) + "\n")
    if args.output:
        args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result["summary"], indent=2, allow_nan=False))
