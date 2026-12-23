"""Study engine tests. The shunt no-load case has a closed-form solution."""
import copy
import json
import math
from pathlib import Path
import unittest

from system.study import normalize_request, run_study


class StudyTests(unittest.TestCase):
    def setUp(self):
        self.case = json.loads(Path(__file__).with_name("two_bus.json").read_text())

    def test_sampled_crossing_and_terminal_ratings(self):
        self.case["branch"][0][5] = 30
        self.case["bus"][1][12] = .99
        original = copy.deepcopy(self.case)
        req = {"loads":[1, .25, 0], "profiles":["basic", "qlim"]}
        result = run_study(self.case, req)
        self.assertEqual(self.case, original)
        self.assertEqual(result["first_crossing"]["basic"]["load_multiplier"],1)
        self.assertEqual(len(result["runs"]),6)
        high = result["runs"][0]
        self.assertEqual(high["engineering_status"],"limits_exceeded")
        self.assertEqual(high["voltage"]["min_bus"],2)
        self.assertAlmostEqual(high["voltage"]["min_pu"],.98,places=8)
        self.assertEqual(high["voltage"]["violation_count"],1)
        self.assertEqual(high["thermal"]["overload_count"],1)
        worst = high["thermal"]["worst"][0]
        self.assertEqual(worst["branch_index"],0)
        self.assertAlmostEqual(worst["to_mva"],math.hypot(*self.case["bus"][1][2:4]),places=6)
        self.assertAlmostEqual(high["thermal"]["max_loading_pct"],
                               100*max(worst["from_mva"],worst["to_mva"])/30,places=7)
        self.assertNotIn("intervention",result)
        json.dumps(result, allow_nan=False)

    def test_signed_nominal_shunt_and_paired_outcomes(self):
        self.case["bus"][1][12] = .99
        original = copy.deepcopy(self.case)
        req = {"loads":[0,1], "profiles":["basic"], "intervention":{"bus":2,"shunt_mvar":10}}
        result = run_study(self.case,req)
        self.assertEqual(self.case, original)
        treatment = result["intervention"]
        no_load, loaded = treatment["runs"]
        # Zero constant-power load: V2 = 1/(1-X*Bsh), X=.2, Bsh=10/100.
        self.assertAlmostEqual(no_load["voltage"]["max_pu"],1/(1-.2*.1),places=7)
        self.assertEqual(loaded["voltage"]["violation_count"],0)
        self.assertEqual(treatment["comparison"][1]["outcome"],"cleared")
        self.assertEqual(treatment["comparison"][1]["delta_voltage_violations"],-1)
        self.assertIsNone(treatment["first_crossing"]["basic"])
        req["intervention"]["shunt_mvar"] = -10
        inductive = run_study(self.case,req)["intervention"]["runs"][0]
        self.assertAlmostEqual(inductive["voltage"]["min_pu"],1/(1+.2*.1),places=7)

    def test_preserve_unresolved_runs_and_unrated_branches(self):
        self.case["branch"][0][5] = 0
        self.case["bus"][1][2:4] = [170,0]
        req = {"loads":[0,3], "profiles":["basic"], "intervention":{"bus":2,"shunt_mvar":5}}
        result = run_study(self.case,req)
        zero, unsolved = result["runs"]
        self.assertIsNone(zero["thermal"]["max_loading_pct"])
        self.assertEqual(zero["thermal"]["unrated_count"],1)
        self.assertEqual(unsolved["status"],"solver_failed")
        self.assertIsNone(unsolved["thermal"])
        pair = result["intervention"]["comparison"][1]
        self.assertEqual(pair["outcome"],"unverified")
        self.assertFalse(pair["comparable"])
        self.assertIsNone(pair["delta_overloads"])
        json.dumps(result,allow_nan=False)

    def test_invalid_requests(self):
        for loads in ([1,1], [float("nan")], [True], [-.1], [3.1], list(range(33))):
            with self.assertRaises(ValueError):
                normalize_request({"loads":loads,"profiles":["basic"]})
        req = {"loads":[1],"profiles":["basic"],"intervention":{"bus":4,"shunt_mvar":2}}
        with self.assertRaises(ValueError):
            run_study(self.case, req)
        self.case["bus"][1][1] = 4
        req["intervention"]["bus"] = 2
        with self.assertRaises(ValueError):
            run_study(self.case,req)


if __name__ == "__main__":
    unittest.main()
