"""Analytic parallel-circuit and reference-angle regression for solver adapters."""
import cmath
import copy
import json
import math
from pathlib import Path
import unittest

from conformance.grade import compare
from solver import solve

FOLDER = Path(__file__).parent/"conformance"/"forensics"


class ParallelUnityFixture(unittest.TestCase):
    def test_analytic_expected_values_and_deliberate_corruptions(self):
        case = json.loads((FOLDER/"unity-tap-case.json").read_text())
        oracle = json.loads((FOLDER/"unity-tap-expected.json").read_text())
        vf,vt = [cmath.rect(m,math.radians(d)) for m,d in zip(oracle["vm_pu"],oracle["va_deg"])]
        line = case["branch"][0]
        i = (vf-vt)/complex(line[2],line[3])
        for terminal, voltage, current in (("from",vf,i),("to",vt,-i)):
            end = 100*voltage*(current + 0.5j*line[4]*voltage).conjugate()
            for power in oracle[f"branch_{terminal}_mva"]:
                self.assertLess(abs(complex(*power)-end),1e-10)
        identity = {"angle_shift_deg":0,"bus_map":{1:1,2:2},"branch_targets":[[0],[1]]}
        solved = solve(case)
        self.assertTrue(compare(oracle,solved,identity,100)["passed"])
        series_only = copy.deepcopy(solved)
        for terminal,voltage in (("from",vf),("to",vt)):
            series_only[f"branch_{terminal}_mva"][1][1] += 100*.5*line[4]*abs(voltage)**2
        self.assertEqual(compare(oracle,series_only,identity,100)["failed_metrics"],["branch_terminal_pu"])
        shifted = copy.deepcopy(solved)
        shifted["va_deg"] = [a-30 for a in shifted["va_deg"]]
        self.assertEqual(compare(oracle,shifted,identity,100)["failed_metrics"],["angle_deg"])
        self.assertTrue(compare(oracle,shifted,{**identity,"angle_shift_deg":-30},100)["passed"])
