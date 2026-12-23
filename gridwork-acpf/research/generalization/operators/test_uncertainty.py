"""Deterministic ideal, bounded-error, binary32, and non-identifiability controls."""
import cmath
from fractions import Fraction
import json
import math
import struct
import sys
import unittest

from controls import fixture
from operators import Unsupported, assess, currents, cx, make_plan, model, observations, probes
from uncertainty import _Complex, _float_bound, review


def clique(k):
    c = fixture()
    c["bus"] = [[i, 3 if i == 1 else 1, 0, 0, 0, 0, 1, 1, 0, 110, 1, 1.1, .9]
                for i in range(1, k + 1)]
    c["gen"][0][0] = 1
    c["branch"] = [[i, j, .011, .13, .023, 200, 200, 200, 1.031, 5, 1, -360, 360]
                   for i in range(1, k + 1) for j in range(i + 1, k + 1)]
    return c


def inputs(c):
    ids, graph, rows = model(c)
    k, vs = probes(ids, graph)
    return k, rows, vs


def observed_error_upper(rows, vs, obs):
    """Compare fixture current samples to exact products of the generating binary64 stamp and voltages."""
    worst = Fraction(0)
    for v, p in zip(vs, obs["probes"], strict=True):
        for rec in p["currents_pu"]:
            f, t, source = rows[rec[0] - 1]
            for side in range(2):
                a, b = source[2 * side:2 * side + 2]
                true = _Complex.of(a) * _Complex.of(v[f]) + _Complex.of(b) * _Complex.of(v[t])
                delta = _Complex.of(cx(rec[3 + side])) - true
                worst = max(worst, delta.norm_bounds()[1])
    return _float_bound(worst, True)


def f32(x):
    return struct.unpack("!f", struct.pack("!f", x))[0]


def current32(a, b, vf, vt):
    def re_im_product(s, v):
        sr, si, vr, vi = map(f32, (s.real, s.imag, v.real, v.imag))
        return (f32(f32(sr * vr) - f32(si * vi)), f32(f32(sr * vi) + f32(si * vr)))
    ar, ai = re_im_product(a, vf)
    br, bi = re_im_product(b, vt)
    return complex(f32(ar + br), f32(ai + bi))


def bounded_trial(k):
    c = clique(k)
    _, rows, vs = inputs(c)
    z = vs[1]
    row_idx = min(range(len(rows)), key=lambda i: abs(z[rows[i][0]] - z[rows[i][1]]))
    f, t, _ = rows[row_idx]
    readings = [currents(rows, v) for v in vs]
    eps, tol = 1e-6, 5e-6
    # Opposed radial errors in the two samples nearly attain the coefficient disk.
    for p, error in enumerate((-.99 * eps, .99 * eps * z[t] / abs(z[t]))):
        a, b = readings[p][row_idx]
        readings[p][row_idx] = a + error, b
    obs = observations(make_plan(c), readings)
    raw = assess(c, obs, tol=tol)[0]
    robust = review(c, obs, current_error_pu=eps, coefficient_tolerance_pu=tol)
    return {"colors": k, "separation": abs(z[f] - z[t]),
            "error_budget": eps, "audited_current_error": observed_error_upper(rows, vs, obs),
            "raw_coefficient_error": raw["peak_coefficient_error_pu"], "raw_status": raw["status"],
            "coefficient_radius": robust["max_coefficient_radius_pu"], "bounded_status": robust["status"]}


def float32_trial(k):
    c = clique(k)
    _, rows, vs = inputs(c)
    readings = [[tuple(current32(co[s], co[s + 1], v[f], v[t]) for s in (0, 2))
                 for f, t, co in rows] for v in vs]
    obs = observations(make_plan(c), readings)
    eps, tol = 4e-6, 5e-6
    raw = assess(c, obs, tol=tol)[0]
    robust = review(c, obs, current_error_pu=eps, coefficient_tolerance_pu=tol)
    return {"colors": k, "error_budget": eps,
            "audited_current_error": observed_error_upper(rows, vs, obs),
            "raw_coefficient_error": raw["peak_coefficient_error_pu"], "raw_status": raw["status"],
            "coefficient_radius": robust["max_coefficient_radius_pu"], "bounded_status": robust["status"]}


def hidden_change():
    c = clique(32)
    _, rows, vs = inputs(c)
    eps, tol, change = 1e-6, 3e-6, 3.2e-6
    f, t, _ = min(rows, key=lambda r: max(abs(v[r[0]] - v[r[1]]) for v in vs))
    altered = [(i, j, (a + change, b - change, g, h) if (i, j) == (f, t) else (a, b, g, h))
               for i, j, (a, b, g, h) in rows]
    obs = observations(make_plan(c), [currents(rows, v) for v in vs])
    raw = assess(c, obs, tol=tol)[0]
    bounded = review(c, obs, current_error_pu=eps, coefficient_tolerance_pu=tol)
    actual = max(abs(a - b) for (_, _, src), (_, _, alt) in zip(rows, altered) for a, b in zip(src, alt))
    return {"row_endpoints": [f, t], "actual_coefficient_error": actual, "coefficient_tolerance": tol,
            "error_budget": eps, "audited_current_error": observed_error_upper(altered, vs, obs),
            "raw_status": raw["status"], "bounded_status": bounded["status"]}


def blind_controls():
    c = fixture()
    _, rows, vs = inputs(c)
    plan = make_plan(c)
    true = [currents(rows, v) for v in vs]
    # A smooth extra from-end current is zero at every tested voltage.
    def nonlinear_current(v):
        return 25 * math.prod(v[42] - u[42] for u in vs)
    nonlinear = [[(a + nonlinear_current(v), b) if i == 0 else (a, b)
                  for i, (a, b) in enumerate(values)] for values, v in zip(true, vs)]
    nonlinear_obs = observations(plan, nonlinear)
    other = {17: 1 + 0j, 42: cmath.rect(.97, .30)}
    physical = [(rows[i][0], rows[i][1], rows[1-i][2]) for i in range(2)]
    # The source labels assigned by an incorrect crosswalk undo the physical swap.
    mislabeled = observations(plan, [list(reversed(currents(physical, v))) for v in vs])
    return {"nonlinear_raw_status": assess(c, nonlinear_obs)[0]["status"],
            "nonlinear_bounded_status": review(c, nonlinear_obs, current_error_pu=1e-12)["status"],
            "off_probe_nonlinear_error_pu": abs(nonlinear_current(other)),
            "parallel_label_exchange_identical_observations": mislabeled == observations(plan, true),
            "parallel_true_coefficient_error_pu": max(abs(x - y) for (_, _, a), (_, _, b) in
                                                      zip(rows, physical) for x, y in zip(a, b)),
            "parallel_raw_status": assess(c, mislabeled)[0]["status"]}


class UncertaintyTests(unittest.TestCase):
    def test_bounded_error_scaling_and_abstention(self):
        for k in (2, 3, 4, 8, 16, 32):
            with self.subTest(k=k):
                r = bounded_trial(k)
                self.assertLessEqual(r["audited_current_error"], r["error_budget"])
                self.assertAlmostEqual(r["raw_coefficient_error"] / r["coefficient_radius"], .99, places=7)
                self.assertNotEqual(r["bounded_status"], "different_under_assumptions")
                if k == 2:
                    self.assertEqual(r["bounded_status"], "within_tolerance_under_assumptions")
                if k == 32:
                    self.assertNotEqual(r["raw_status"], "within_tolerance")
                    self.assertEqual(r["bounded_status"], "indeterminate")

    def test_binary32_kernel(self):
        for k in (2, 8, 32):
            with self.subTest(k=k):
                r = float32_trial(k)
                self.assertLessEqual(r["audited_current_error"], r["error_budget"])
                self.assertLessEqual(r["raw_coefficient_error"], r["coefficient_radius"])

    def test_hidden_change(self):
        r = hidden_change()
        self.assertGreater(r["actual_coefficient_error"], r["coefficient_tolerance"])
        self.assertLessEqual(r["audited_current_error"], r["error_budget"])
        self.assertEqual(r["raw_status"], "within_tolerance")
        self.assertEqual(r["bounded_status"], "indeterminate")

    def test_probes_cannot_verify_linearity_or_ids(self):
        r = blind_controls()
        self.assertEqual(r["nonlinear_raw_status"], "within_tolerance")
        self.assertEqual(r["nonlinear_bounded_status"], "within_tolerance_under_assumptions")
        self.assertGreater(r["off_probe_nonlinear_error_pu"], 1)
        self.assertTrue(r["parallel_label_exchange_identical_observations"])
        self.assertEqual(r["parallel_true_coefficient_error_pu"], 5)

    def test_exact_threshold(self):
        c = fixture()
        for b in c["branch"]:
            b[10] = 0
        _, rows, vs = inputs(c)
        active = [(f, t, (1 + 0j, 0j, 0j, 0j)) for f, t, _ in rows]
        obs = observations(make_plan(c), [currents(active, v) for v in vs])
        score = review(c, obs, current_error_pu=0, coefficient_tolerance_pu=1)
        self.assertEqual(score["status"], "within_tolerance_under_assumptions")
        self.assertEqual(score["peak_coefficient_error_upper_pu"], 1)
        below = math.nextafter(1.0, 0.0)
        score = review(c, obs, current_error_pu=0, coefficient_tolerance_pu=below)
        self.assertEqual(score["status"], "different_under_assumptions")

    def test_definite_and_inconsistent(self):
        c = fixture()
        _, rows, vs = inputs(c)
        obs = observations(make_plan(c), [currents(rows[::-1], v) for v in vs])
        result = review(c, obs, current_error_pu=1e-8)
        self.assertEqual(result["row_counts"]["forced_different"], 2)
        self.assertEqual(result["status"], "different_under_assumptions")
        self.assertLessEqual(result["peak_coefficient_error_lower_pu"], 5)
        self.assertGreaterEqual(result["peak_coefficient_error_upper_pu"], 5)
        self.assertGreaterEqual(result["conditional_max_terminal_bound_mva"], 1210)
        obs["probes"][2]["currents_pu"][0][3][0] += .01
        result = review(c, obs, current_error_pu=1e-8)
        self.assertEqual(result["status"], "inconsistent_with_fixed_local_model_or_budget")
        self.assertEqual(result["row_counts"]["inconsistent"], 1)
        self.assertIsNone(result["conditional_max_terminal_bound_mva"])
        self.assertGreater(result["third_residual_excess_lower_pu"], .009)

    def test_reordered_observations_and_validation(self):
        c = fixture()
        _, rows, vs = inputs(c)
        obs = observations(make_plan(c), [currents(rows, v) for v in vs])
        for p in obs["probes"]:
            p["currents_pu"].reverse()
        self.assertEqual(review(c, obs, current_error_pu=1e-12)["status"], "within_tolerance_under_assumptions")
        with self.assertRaises(Unsupported):
            review(c, obs, current_error_pu=-1)
        obs["probes"][1]["currents_pu"][1][:3] = obs["probes"][1]["currents_pu"][0][:3]
        with self.assertRaises(Unsupported):
            review(c, obs, current_error_pu=1e-12)


if __name__ == "__main__":
    if sys.argv[1:] == ["--stress"]:
        print(json.dumps({"bounded": [bounded_trial(k) for k in (2, 3, 4, 8, 16, 32)],
                          "binary32": [float32_trial(k) for k in (2, 8, 32)],
                          "hidden_change": hidden_change(), "blind_controls": blind_controls()}, indent=2))
    else:
        unittest.main()
