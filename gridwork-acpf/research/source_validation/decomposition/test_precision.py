import copy
import itertools
import random
import unittest

from decompose import Unavailable
from precision import precision_review
from test_decompose import branch, polar_state, source


class PrecisionBounds(unittest.TestCase):
    def test_joint_phase_tap_magnitude_and_terminal_rounding(self):
        rng = random.Random(92873)
        case = source()
        for step_angle in (.001, 2., 85., 180., 400.):
            for _ in range(30):
                case["branch"][0] = branch(19, 4, r=rng.uniform(0, .05), x=rng.choice((.08, -.18)),
                                            b=rng.uniform(-.3, .3), tap=rng.uniform(.85, 1.2),
                                            shift=rng.uniform(-180, 180))
                m = [rng.uniform(.8, 1.3) for _ in range(3)]
                theta = [rng.uniform(-170., 170.) for _ in range(3)]
                state = polar_state(case, m, theta)
                # Use the scalar polar reference to supply physically consistent, high precision powers.
                # Independent coordinate errors need only lie inside their declared half-step intervals.
                state["vm_pu"] = [v + rng.uniform(-.015, .015) for v in m]
                state["va_deg"] = [v + rng.uniform(-.5, .5) * step_angle for v in theta]
                for key in ("branch_from_mva", "branch_to_mva"):
                    state[key] = [[round(p, 1), round(q, 2)] for p, q in state[key]]
                report = precision_review(case, state, .03, step_angle, .1, .01, threshold=0, rows=True)
                self.assertTrue(all(r["abs_residual_lower_bound"] == 0. for r in report["component_rows"]))

    def test_half_step_corners_and_zero_magnitude(self):
        case = source()
        for signs in itertools.product((-1, 1), repeat=4):
            state = polar_state(case, [.02 + .02*signs[0], 1.1 + .02*signs[1], 1.],
                                [90 + signs[2]*5, 45 + signs[3]*5, 10])
            state.update(vm_pu=[.02, 1.1, 1.], va_deg=[90, 45, 10])
            report = precision_review(case, state, .04, 10, 0, 0, threshold=0)
            self.assertTrue(all(d["resolved_above_threshold"] == 0 for d in report["by_unit"].values()))

    def test_unit_specific_steps_and_offline_tolerance(self):
        case = source()
        state = polar_state(case, [1., 1., 1.], [0., 0., 0.])
        state["branch_from_mva"][3] = [.5, .7]
        report = precision_review(case, state, .1, .2, 1., .2, threshold=.01, rows=True)
        mw, mvar = [r for r in report["component_rows"] if r["row"] == 4 and r["side"] == "from"]
        self.assertEqual(mw["rounding_envelope"], .5)
        self.assertEqual(mw["abs_residual_lower_bound"], 0.)
        self.assertEqual(mvar["rounding_envelope"], .1)
        self.assertAlmostEqual(mvar["abs_residual_lower_bound"], .6)
        self.assertEqual(report["by_unit"]["MVAr"]["resolved_above_threshold"], 1)

    def test_self_loop_shared_phase(self):
        case = source()
        case["branch"] = [branch(19, 19, tap=1.04, shift=40)]
        state = polar_state(case, [1.2, 1.1, .9], [75, 0, 10])
        report = precision_review(case, state, 0, 30, 0, 0, rows=True)
        self.assertTrue(all(r["rounding_envelope"] == 0 for r in report["component_rows"]))

    def test_reordering_and_invalid_resolution(self):
        case = source()
        state = polar_state(case, [1.01, .94, 1.02], [10., 8., -40.])
        swapped = copy.deepcopy(state)
        for key in ("va_deg", "vm_pu", "bus_ids"):
            swapped[key].reverse()
        self.assertEqual(precision_review(case, state, .01, .001, .1, .01),
                         precision_review(case, swapped, .01, .001, .1, .01))
        for invalid in (-1, True, None, float("nan"), float("inf")):
            with self.subTest(value=invalid), self.assertRaises(Unavailable):
                precision_review(case, state, 0, invalid, 0, 0)


if __name__ == "__main__":
    unittest.main()
