"""Run from gridwork-acpf using python -m unittest -v arena.test_generator_allocation."""
import copy
import math
import unittest

from arena.generator_allocation import allocate_generators


def gen(bus, p, q, low, high, status=1):
    return [bus, p, q, high, low, 1.0, 100, status]


def solve_rows(buses, gens, generation, result_ids=None):
    case = {"baseMVA": 100.0, "bus": buses, "gen": gens}
    result = {"converged": True, "bus_ids": result_ids or [b[0] for b in buses],
              "generation_by_bus_mva": generation}
    originals = copy.deepcopy((case, result))
    report = allocate_generators(case, result)
    if (case, result) != originals:
        raise AssertionError("allocation modified the case or solution")
    return report


class AllocationTests(unittest.TestCase):
    def test_first_online_slack_and_finite_q_ranges(self):
        # Span 50 and 150, sum of minima -40. For total Q=60 each
        # unit uses half its own range, giving +15 and +45 MVAr.
        rows = [gen(7, 91, 91, -5, 5, 0), gen(7, 25, 0, -10, 40),
                gen(7, 35, 0, -30, 120)]
        r = solve_rows([[7, 3]], rows, [[120, 60]])
        self.assertEqual(r["pg_mw"], [0, 85, 35])
        self.assertEqual(r["qg_mvar"], [0, 15, 45])
        self.assertEqual(r["multi_generator_bus_ids"], [7])
        self.assertTrue(r["modeled_dispatch"])

    def test_pq_schedules_isolated_and_reordered_ids(self):
        rows = [gen(16, 7, -1, -5, 5), gen(16, 3, 4, 0, 5),
                gen(8, 10, 0, -50, 50), gen(10, 11, 10, -30, 60)]
        r = solve_rows([[16, 1], [8, 3], [10, 4]], rows,
                       [[20, 5], [0, 0], [10, 3]], [8, 10, 16])
        self.assertEqual(r["pg_mw"], [7, 3, 20, 0])
        self.assertEqual(r["qg_mvar"], [-1, 4, 5, 0])

    def test_unbounded_mixed_limits_match_pfsoln_finite_proxy(self):
        # M=|6|+|4|+|2|+|8|=20. Effective ranges are [-20,4] and
        # [-2,8]. Q=6 yields utilization (6+22)/(24+10)=28/34.
        r = solve_rows([[9, 2]], [gen(9, 11, 0, -math.inf, 4), gen(9, 3, 0, -2, 8)],
                       [[14, 6]])
        self.assertEqual(r["pg_mw"], [11, 3])
        self.assertAlmostEqual(r["qg_mvar"][0], -20+24*28/34)
        self.assertAlmostEqual(r["qg_mvar"][1], -2+10*28/34)

    def test_fixed_ranges_share_violation_equally(self):
        r = solve_rows([[1, 3]], [gen(1, 1, 0, -3, -3), gen(1, 2, 0, 8, 8)], [[9, 11]])
        self.assertEqual(r["qg_mvar"], [0, 11])

    def test_finite_overload_is_preserved_for_evaluation(self):
        r = solve_rows([[1, 3]], [gen(1, 1, 0, 0, 2), gen(1, 2, 0, 0, 6)], [[9, 12]])
        self.assertEqual(r["qg_mvar"], [3, 9])

    def test_bad_totals_and_bad_bounds_raise(self):
        with self.assertRaisesRegex(ValueError, "do not reproduce"):
            solve_rows([[4, 1]], [gen(4, 8, 4, -30, 30)], [[8, 9]])
        with self.assertRaisesRegex(ValueError, "reactive limits"):
            solve_rows([[4, 2]], [gen(4, 8, 4, 9, 1)], [[8, 4]])
        with self.assertRaisesRegex(ValueError, "do not match"):
            solve_rows([[4, 3]], [gen(4, 8, 4, -1, 1)], [[8, 4]], result_ids=[5])
        with self.assertRaisesRegex(ValueError, "converged"):
            allocate_generators({}, {"converged": False})


if __name__ == "__main__":
    unittest.main()
