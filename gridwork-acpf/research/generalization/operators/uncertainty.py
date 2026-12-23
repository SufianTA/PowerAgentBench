"""Conditional coefficient tests with an absolute complex-current error budget."""
import argparse
from dataclasses import dataclass
from fractions import Fraction
import json
import math
from pathlib import Path
import sys

from operators import assess, cx, model, number, probes, require


@dataclass(frozen=True)
class _Complex:
    """Cartesian complex number with exact rational arithmetic."""
    re: Fraction
    im: Fraction

    @classmethod
    def of(cls, value):
        return cls(Fraction(value.real), Fraction(value.imag))

    def __add__(self, other):
        return _Complex(self.re + other.re, self.im + other.im)

    def __sub__(self, other):
        return _Complex(self.re - other.re, self.im - other.im)

    def __mul__(self, other):
        return _Complex(self.re * other.re - self.im * other.im,
                        self.im * other.re + self.re * other.im)

    def square_norm(self):
        return self.re * self.re + self.im * self.im

    def __truediv__(self, other):
        denominator = other.square_norm()
        return _Complex((self.re * other.re + self.im * other.im) / denominator,
                        (self.im * other.re - self.re * other.im) / denominator)

    def norm_bounds(self):
        """Enclose the square root with relative interval width below 2**-79."""
        q = self.square_norm()
        if not q:
            return q, q
        exponent = (q.numerator.bit_length() - q.denominator.bit_length()) // 2 - 80
        unit = Fraction(2) ** exponent
        scaled = q / (unit * unit)
        root = math.isqrt(scaled.numerator // scaled.denominator)
        lo = root * unit
        return lo, lo if lo * lo == q else lo + unit


def _float_bound(value, upward):
    """Serialize a rational endpoint without rounding into its interval."""
    result = float(value)
    if (upward and result < value) or (not upward and result > value):
        result = math.nextafter(result, math.inf if upward else -math.inf)
    require(math.isfinite(result), "report endpoint exceeds binary64")
    return result


def review(case, obs, *, current_error_pu, coefficient_tolerance_pu=1e-8, vmax=1.1):
    """Bound the true coefficient gap assuming known rows, support, probes and error budget."""
    eps = Fraction(number(current_error_pu))
    tolerance = Fraction(number(coefficient_tolerance_pu))
    require(eps >= 0 and tolerance > 0 and number(vmax) > 0, "invalid budget or tolerance")
    # Reuse the complete v1 plan/roster validator, including labels and permutations.
    assess(case, obs, tol=coefficient_tolerance_pu, vmax=vmax)
    ids, graph, rows = model(case)
    _, voltages = probes(ids, graph)
    z, w = ({bus: _Complex.of(value) for bus, value in v.items()} for v in voltages[1:])
    by_probe = [{r[0]: r[3:5] for r in p["currents_pu"]} for p in obs["probes"]]
    counts = dict(forced_different=0, within_tolerance=0, indeterminate=0, inconsistent=0)
    peak_lower = peak_upper = peak_radius = peak_power = worst_excess = Fraction(0)
    witness = None
    for row_id, (f, t, source) in enumerate(rows, 1):
        separation = z[f] - z[t]
        min_separation, _ = separation.norm_bounds()
        radii = [eps * (1 + zz.norm_bounds()[1]) / min_separation for zz in (z[t], z[f])]
        weight1 = (w[f] - w[t]) / separation
        weight0 = w[t] - weight1 * z[t]
        residual_limit = eps * (1 + weight0.norm_bounds()[1] + weight1.norm_bounds()[1])
        row_lower = row_upper = Fraction(0)
        inconsistent = False
        for side in range(2):
            m0, m1, m2 = (_Complex.of(cx(p[row_id][side])) for p in by_probe)
            a = (m1 - z[t] * m0) / separation
            b = (z[f] * m0 - m1) / separation
            residual = m2 - weight0 * m0 - weight1 * m1
            excess = residual.norm_bounds()[0] - residual_limit
            inconsistent |= excess > 0
            worst_excess = max(worst_excess, excess)
            terminal_upper = Fraction(0)
            for end, (coeff, radius) in enumerate(zip((a, b), radii)):
                delta = coeff - _Complex.of(source[2 * side + end])
                low, high = delta.norm_bounds()
                lower, upper = max(0, low - radius), high + radius
                if witness is None or lower > peak_lower:
                    witness = {"row": row_id, "from_bus": f, "to_bus": t,
                               "coefficient": ("ff", "ft", "tf", "tt")[2 * side + end]}
                peak_lower, peak_upper = max(peak_lower, lower), max(peak_upper, upper)
                row_lower, row_upper = max(row_lower, lower), max(row_upper, upper)
                terminal_upper += upper
            peak_power = max(peak_power, terminal_upper)
        peak_radius = max(peak_radius, *radii)
        if inconsistent:
            counts["inconsistent"] += 1
        elif row_lower > tolerance:
            counts["forced_different"] += 1
        elif row_upper <= tolerance:
            counts["within_tolerance"] += 1
        else:
            counts["indeterminate"] += 1
    if counts["inconsistent"]:
        status = "inconsistent_with_fixed_local_model_or_budget"
    elif counts["forced_different"]:
        status = "different_under_assumptions"
    elif counts["indeterminate"]:
        status = "indeterminate"
    else:
        status = "within_tolerance_under_assumptions"
    power = Fraction(case["baseMVA"]) * Fraction(vmax) ** 2 * peak_power
    return {"schema": "ac-operator-uncertainty/v1", "status": status, "rows": len(rows),
            "row_counts": counts, "current_error_pu": current_error_pu,
            "coefficient_tolerance_pu": coefficient_tolerance_pu,
            "peak_coefficient_error_lower_pu": _float_bound(peak_lower, False),
            "peak_coefficient_error_upper_pu": _float_bound(peak_upper, True),
            "max_coefficient_radius_pu": _float_bound(peak_radius, True),
            "lower_bound_witness": witness,
            "third_residual_excess_lower_pu": _float_bound(worst_excess, False),
            "vmax_pu": vmax,
            "conditional_max_terminal_bound_mva": None if counts["inconsistent"] else _float_bound(power, True)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation", choices=("review",))
    p.add_argument("case", type=Path)
    p.add_argument("observations", type=Path)
    p.add_argument("--current-error-pu", required=True, type=float)
    p.add_argument("--coefficient-tolerance-pu", default=1e-8, type=float)
    p.add_argument("--vmax", default=1.1, type=float)
    args = p.parse_args()
    try:
        case, obs = (json.loads(path.read_text(encoding="utf-8")) for path in (args.case, args.observations))
        result = review(case, obs, current_error_pu=args.current_error_pu,
                        coefficient_tolerance_pu=args.coefficient_tolerance_pu, vmax=args.vmax)
    except (ValueError, OSError, TypeError, KeyError, AttributeError, OverflowError, IndexError, ZeroDivisionError) as exc:
        result = {"status": "unavailable", "reason": str(exc)}
    print(json.dumps(result, indent=2, allow_nan=False))
    return {"within_tolerance_under_assumptions": 0, "different_under_assumptions": 1}.get(result["status"], 2)


if __name__ == "__main__":
    sys.exit(main())
