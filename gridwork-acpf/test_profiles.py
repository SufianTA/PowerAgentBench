import copy
import json
import math
from pathlib import Path
import unittest

from audit import evaluate
from solver import solve


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.case = json.loads(Path(__file__).with_name("two_bus.json").read_text())

    def test_known_phasor(self):
        result = solve(self.case)
        self.assertTrue(result["converged"], result)
        self.assertAlmostEqual(result["vm_pu"][1], 0.98, places=8)
        self.assertAlmostEqual(math.radians(result["va_deg"][1]), -0.06, places=8)
        self.assertTrue(evaluate(self.case, result)["passed"])
        corrupted = copy.deepcopy(result)
        corrupted["branch_to_mva"][0][0] += 0.02
        self.assertFalse(evaluate(self.case, corrupted)["passed"])

    def test_generator_limits_change_voltage(self):
        case = self.case
        case["bus"][1][1] = 2
        case["bus"][1][3] = 30
        case["gen"].append([2, 10, 0, 2, -2, 1, 100, 1, 200, 0])
        basic = solve(case)
        limited = solve(case, enforce_q_limits=True)
        self.assertTrue(basic["converged"], basic)
        self.assertTrue(limited["converged"], limited)
        self.assertAlmostEqual(basic["vm_pu"][1], 1.0, places=8)
        self.assertLess(limited["vm_pu"][1], 0.99)
        self.assertFalse(evaluate(case, basic, enforce_q_limits=True)["passed"])
        audit = evaluate(case, limited, enforce_q_limits=True)
        self.assertTrue(audit["passed"], audit)
        self.assertAlmostEqual(audit["generation_by_bus"][1]["qg_mvar"], 2.0, places=5)


    def test_generator_lower_reactive_limit(self):
        case = self.case
        case["bus"][1][1] = 2
        case["bus"][1][3] = -30
        case["gen"].append([2, 10, 0, 2, -2, 1, 100, 1, 200, 0])
        basic = solve(case)
        limited = solve(case, enforce_q_limits=True)
        self.assertTrue(basic["converged"], basic)
        self.assertTrue(limited["converged"], limited)
        self.assertAlmostEqual(basic["vm_pu"][1], 1.0, places=8)
        self.assertGreater(limited["vm_pu"][1], 1.01)
        audit = evaluate(case, limited, enforce_q_limits=True)
        self.assertTrue(audit["passed"], audit)
        self.assertAlmostEqual(audit["generation_by_bus"][1]["qg_mvar"], -2.0, places=5)

    def test_unbounded_generator_limits(self):
        case = self.case
        case["gen"][0][3:5] = [math.inf, -math.inf]
        result = solve(case, enforce_q_limits=True)
        self.assertTrue(result["converged"], result)
        self.assertAlmostEqual(result["vm_pu"][1], 0.98, places=8)


if __name__ == "__main__":
    unittest.main()
