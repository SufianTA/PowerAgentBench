import unittest

from three_bus import admissible_solutions, boundaries, matpower_case, run_sweep, solve


class AnalyticFamilyTests(unittest.TestCase):
    def test_same_initial_violations_opposite_outcomes(self):
        cases = [matpower_case(10, 10, c, .1, .25) for c in (4, 20)]
        self.assertEqual(cases[0]["gen"], cases[1]["gen"])
        self.assertEqual(cases[0]["bus"], cases[1]["bus"])
        masks = [admissible_solutions(10, 10, c, .1, .25)[0][:2] for c in (4, 20)]
        self.assertEqual(masks, [(False, False), (True, False)])

    def test_false_positive_in_strict_between_region(self):
        linear, exact = boundaries(10, 4, .1)
        b = (linear + exact) / 2
        self.assertGreater(b, linear)
        va, vb, qa, qb = solve(10, 10, 4, .1, b)
        self.assertLess(va, 1)
        self.assertGreater(vb, 1)
        self.assertAlmostEqual(qa, -.1, places=12)
        self.assertAlmostEqual(qb, b, places=12)
        self.assertEqual(admissible_solutions(10, 10, 4, .1, b)[0][:2], (False, False))

    def test_equality_is_same_state_under_two_masks(self):
        _, b = boundaries(10, 4, .1)
        frozen, released = admissible_solutions(10, 10, 4, .1, b)
        self.assertNotEqual(frozen[:2], released[:2])
        for lhs, rhs in zip(frozen[2:], released[2:]):
            self.assertAlmostEqual(lhs, rhs, places=11)

    def test_whole_manufactured_sweep(self):
        summary = run_sweep()["summary"]
        self.assertEqual(summary["states"], 405)
        self.assertEqual(summary["strict_linear_false_positives"], 81)
        self.assertEqual(summary["strict_linear_false_negatives"], 0)
        self.assertLess(summary["max_boundary_error_pu_q"], 1e-10)


if __name__ == "__main__":
    unittest.main()
