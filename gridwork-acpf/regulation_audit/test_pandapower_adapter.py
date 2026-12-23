"""Physical invariants and scope checks for the pandapower input adapter."""
import cmath
import copy
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pandapower_adapter import prepare_pandapower_case


def sample():
    return {"baseMVA": 100, "bus": [[1, 3, 0, 0, 0, 0, 1, 1, 0, 138, 1, 1.1, .9],
                                    [2, 2, 0, 0, 0, 0, 1, 1, 0, 230, 1, 1.1, .9]],
            "gen": [[1, 40, 0, 99, -99, 1, 100, 1, 90, 0],
                    [2, 10, 4, 20, -5, 1.03, 50, 1, 35, 1],
                    [2, 20, 5, 40, -7, 1.03, 75, 1, 55, 5],
                    [2, 10, 0, 10, -2, 1.04, 10, 0, 21, 2]],
            "branch": [[1, 2, .0023, .0839, 0, 400, 510, 600, 1.03, 0, 1, -120, 90]]}


def powers(branch, v):
    f, t, r, x = branch[:4]
    tap = branch[8] or 1
    series = (v[f] / tap - v[t]) / complex(r, x)
    return {f: v[f] * (series / tap).conjugate(), t: -v[t] * series.conjugate()}


class AdapterTests(unittest.TestCase):
    def test_two_port_equivalence_and_source_immutability(self):
        for tap in (.80, .99, 1.03, 1.25):
            case = sample()
            case["branch"][0][8] = tap
            reference = copy.deepcopy(case)
            converted, trace = prepare_pandapower_case(case)
            self.assertEqual(case, reference)
            self.assertEqual(trace["reoriented_branches_1based"], [1])
            self.assertEqual(converted["branch"][0][11:13], [-90, 120])
            self.assertEqual(converted["gen"], case["gen"])
            self.assertEqual(trace["source_generators_1based"], [[1], [2], [3], [4]])
            for theta in (-.4, -.1, .03, .6):
                phasors = {1: cmath.rect(1.035, theta), 2: cmath.rect(.95, .07)}
                before, after = [powers(m["branch"][0], phasors) for m in (case, converted)]
                for bus in phasors:
                    self.assertLess(abs(before[bus] - after[bus]), 1e-12)
            converted["bus"][0][9] = 0
            self.assertEqual(case, reference)

    def test_identity_for_already_oriented_and_unity_branches(self):
        for tap, swap, status in [(1.02, True, 1), (1., False, 1), (0., False, 1), (1.02, False, 0)]:
            case = sample()
            row = case["branch"][0]
            row[8], row[10] = tap, status
            if swap:
                row[0], row[1] = row[1], row[0]
            updated, trace = prepare_pandapower_case(case)
            self.assertEqual(updated, case)
            self.assertEqual(trace["reoriented_branches_1based"], [])

    def test_aggregate_only_online_local_pv_rows(self):
        case = sample()
        old = copy.deepcopy(case)
        result, trace = prepare_pandapower_case(case, aggregate_pv=True)
        self.assertEqual(case, old)
        self.assertEqual(trace["source_generators_1based"], [[1], [2, 3], [4]])
        self.assertEqual(result["gen"][1], [2, 30, 9, 60, -12, 1.03, 125, 1, 90, 6])
        self.assertEqual(result["gen"][2], case["gen"][3])

    def test_refuse_non_equivalent_aggregation(self):
        for key in ("vg", "cost", "curve"):
            case = sample()
            if key == "vg":
                case["gen"][2][5] += .01
            elif key == "cost":
                case["gencost"] = [[2, 0, 0, 1, 1]] * 4
            else:
                case["gen"][2].extend([1, 2, 3, 4, 5, 6])
            with self.assertRaises(ValueError):
                prepare_pandapower_case(case, aggregate_pv=True)
            self.assertEqual(prepare_pandapower_case(case)[0]["gen"], case["gen"])

    def test_infinite_bounds_are_explicit_and_original_rows_remain_identifiable(self):
        for column, marker in ((3, "+inf"), (4, "-inf"), (3, math.inf)):
            case = sample()
            case["gen"][2][column] = marker
            preserved, groups = prepare_pandapower_case(case)
            self.assertEqual(preserved["gen"][2][column], marker)
            self.assertEqual(groups["source_generators_1based"], [[1], [2], [3], [4]])
            with self.assertRaisesRegex(ValueError, "finite numeric generator fields and Q bounds"):
                prepare_pandapower_case(case, aggregate_pv=True)
            self.assertEqual(case["gen"][2][column], marker)

    def test_refuse_unsupported_transformer_parameters(self):
        for index, value in ((4, .02), (8, -1.), (8, math.inf), (9, 2.)):
            case = sample()
            case["branch"][0][index] = value
            with self.assertRaises(ValueError):
                prepare_pandapower_case(case)
        case = sample()
        case["bus"][0][9] = 0
        with self.assertRaises(ValueError):
            prepare_pandapower_case(case)


if __name__ == "__main__":
    unittest.main()
