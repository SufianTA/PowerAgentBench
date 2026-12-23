"""Check a transformer's two terminal powers before and after reversing its row."""
import argparse
import cmath
import json
import math


def powers(v_from, v_to, impedance, tap, base_mva):
    """Positive P+jQ enters the component at the named terminal; b=phase=0."""
    series_current = (v_from / tap - v_to) / impedance
    return (base_mva * v_from * (series_current / tap).conjugate(),
            -base_mva * v_to * series_current.conjugate())


def check(tap):
    if not math.isfinite(tap) or tap <= 0:
        raise ValueError("tap must be finite and positive")
    v_a = cmath.rect(1.035, math.radians(3.0))
    v_b = cmath.rect(0.987, math.radians(-2.0))
    impedance = 0.018 + 0.175j
    original = powers(v_a, v_b, impedance, tap, 100.0)
    def difference(z):
        reversed_pair = powers(v_b, v_a, z, 1/tap, 100.0)
        return max(abs(a-b) for a,b in zip(original,reversed(reversed_pair)))
    return {"tap":tap, "from_P_MW":original[0].real, "from_Q_MVAr":original[0].imag,
            "to_P_MW":original[1].real, "to_Q_MVAr":original[1].imag,
            "corrected_terminal_gap_MVA":difference(impedance*tap*tap),
            "reciprocal_only_gap_MVA":difference(impedance)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tap", type=float, default=1.08)
    a = parser.parse_args()
    result = check(a.tap)
    print(json.dumps(result, indent=2, allow_nan=False))
    if result["corrected_terminal_gap_MVA"] > 1e-9:
        raise SystemExit("Equivalent representation failed the round-trip tolerance")
