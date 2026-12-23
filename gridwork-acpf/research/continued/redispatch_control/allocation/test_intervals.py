import unittest
from itertools import product
from intervals import construct, decimal_text, exact, intervals, summarize


class IntervalTests(unittest.TestCase):
    def test_coordinate_projections_against_exhaustive_integer_grid(self):
        options = [(-2, 0), (-1, 2), (1, 1)]
        for boxes in product(options, repeat=3):
            by_total = {}
            for point in product(*(range(lo, hi + 1) for lo, hi in boxes)):
                by_total.setdefault(sum(point), []).append(point)
            for total in range(-7, 8):
                points = by_total.get(total, [])
                projected = (
                    [(min(col), max(col)) for col in zip(*points)] if points else None
                )
                self.assertEqual(intervals(total, boxes), projected)

    def test_asymmetric_range_and_both_extremes_attainable(self):
        boxes = [(exact(-5), exact(6)), (exact(0), exact(2)), (exact(-3), exact(4))]
        total = exact(6)
        bounds = intervals(total, boxes)
        self.assertEqual(bounds, [(0, 6), (0, 2), (-2, 4)])
        for i, (lo, hi) in enumerate(bounds):
            for endpoint in (lo, hi):
                vec = construct(total, boxes, (i, endpoint))
                self.assertEqual(sum(vec), total)
                self.assertEqual(vec[i], endpoint)
                self.assertTrue(all(a <= v <= b for (a, b), v in zip(boxes, vec)))

    def test_infeasible_upper_lower(self):
        boxes = [(exact(-1), exact(2)), (exact(1), exact(5))]
        self.assertFalse(summarize(exact(8), boxes)["feasible"])
        self.assertFalse(summarize(exact(-1), boxes)["feasible"])

    def test_fixed_and_exact_boundary(self):
        boxes = [(exact(2), exact(2)), (exact(-3), exact(8))]
        self.assertEqual(intervals(exact(10), boxes), [(2, 2), (8, 8)])
        self.assertEqual(construct(exact(-1), boxes), [2, -3])
        self.assertIsNone(
            intervals(exact("10.0000000000000000000000000000000000000001"), boxes)
        )

    def test_decimal_and_pinning(self):
        boxes = [(exact("-0.2"), exact("0.7")), (exact("0.1"), exact("0.9"))]
        got = summarize(exact("0.6"), boxes, (1, exact("0.45")))
        self.assertEqual(got["one_allocation"], ["0.15", "0.45"])
        self.assertEqual(got["unit_intervals"], [["-0.2", "0.5"], ["0.1", "0.8"]])
        self.assertEqual(decimal_text(exact("1e-31")), "0." + "0" * 30 + "1")
        with self.assertRaises(ValueError):
            construct(exact("0.6"), boxes, (1, exact("0.9")))

    def test_bad_input(self):
        for value in ("nan", "Infinity", "bad"):
            with self.assertRaises(ValueError):
                exact(value)
        for boxes in ([], [(2, 1)]):
            with self.assertRaises(ValueError):
                intervals(0, boxes)
