"""Guard policy pairing, finite budgets and counterfactual status bookkeeping."""
import unittest
from copy import deepcopy

from experiment import arm, describe, one, scenario, solve
from risk import screen
from test_solver_controls import bus, generator, line


def three_bus():
    return {"baseMVA":100, "bus":[bus(1,3),bus(2,2,vm=1.04),bus(3,2,vm=.98)],
            "gen":[generator(1,1),generator(2,1.04,qmax=40),generator(2,1.04,qmax=60),
                   generator(3,.98,qmin=-126)],
            "branch":[line(1,2,.2),line(1,3,.2),line(2,3,.05)]}


class Experiment(unittest.TestCase):
    def test_known_wrong_direction_and_independent_fixed_injection(self):
        result=one(three_bus(),"analytic",1.,1.,screen)
        self.assertEqual(result["status"],"paired")
        self.assertTrue(result["primary_label"])
        self.assertEqual(result["freeze"]["audit"]["wrong_direction_buses"],[3])
        self.assertFalse(result["freeze"]["audit"]["passed"])
        self.assertTrue(result["freeze"]["audit"]["electrical_passed"])
        self.assertTrue(result["release"]["audit"]["passed"])
        self.assertLess(result["release"]["audit"]["max_errors"]["fixed_pv_q_pu"],1e-6)
        self.assertEqual(result["forecast"]["predicted_buses"],[3])

    def test_mask_and_newton_budgets_are_finite_and_failures_are_distinct(self):
        case=three_bus()
        basic=solve(case)
        controls,_=describe(case)
        rec,res=arm(case,basic,controls,False,mask_budget=1)
        self.assertIsNone(res)
        self.assertEqual(rec["status"],"mask_budget")
        rec,res=arm(case,basic,controls,False,newton_budget=basic["iterations"])
        self.assertIsNone(res)
        self.assertEqual(rec["status"],"iteration_limit")
        self.assertEqual(rec["incremental_newton_updates"],0)

    def test_transform_preserves_source_and_original_width(self):
        case=three_bus()
        original=deepcopy(case)
        self.assertEqual(scenario(case,1.,1.),original)
        narrow=scenario(case,1.15,0.5)
        self.assertEqual(case,original)
        for old,new in zip(case["gen"],narrow["gen"]):
            self.assertAlmostEqual(new[3]-new[4],0.5*(old[3]-old[4]))
            self.assertAlmostEqual(new[3]+new[4],old[3]+old[4])

    def test_conflicting_colocated_setpoints_left_unclassified(self):
        case=three_bus()
        case["gen"][2][5]=1.02
        self.assertIn("conflicting_setpoints",one(case,"analytic",1.,1.,screen)["status"])
