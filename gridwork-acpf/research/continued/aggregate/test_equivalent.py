import copy
import unittest

from equivalent import UnsupportedCase, prepare


def gen(bus, p, qmin, qmax, on=1, target=1.04):
    return [bus, p, 0, qmax, qmin, target, 100, on, 110, 0]


def fixture():
    return {"version": "2", "baseMVA": 100, "bus": [[8, 2], [101, 3], [20, 1]],
            "branch": [[101, 8], [8, 20]],
            "gen": [gen(20, 3, -1, 1), gen(8, 9, -5, 5, 0, 1.19), gen(101, 0, -200, 200),
                    gen(8, 25, -40, 40), gen(8, 15, -5, 5)]}


class MappingTests(unittest.TestCase):
    def test_source_binding_and_nonmutation(self):
        case = fixture()
        old = copy.deepcopy(case)
        model = prepare(case)
        self.assertEqual(case, old)
        self.assertEqual([r[0] for r in model.case["gen"]], [8, 101, 20])
        self.assertEqual(model.case["gen"][0][1:6], [40, 0, 45, -45, 1.04])
        self.assertEqual(model.source_results([(40, 22.5), (57, 12), (3, 1)]),
                         [(3, 1), (0, 0), (57, 12), (25, 20), (15, 2.5)])

    def test_asymmetric_offsets(self):
        case = fixture()
        case["gen"][3][3:5] = [30, 10]
        case["gen"][4][3:5] = [3, -2]
        result = prepare(case).source_results([(40, 20.5), (0, 0), (3, 0)])
        self.assertEqual([result[3][1], result[4][1]], [20, 0.5])

    def test_fixed_range_equal_violation(self):
        case = fixture()
        case["gen"][3][3:5] = [10, 10]
        case["gen"][4][3:5] = [-2, -2]
        result = prepare(case).source_results([(40, 12), (0, 0), (3, 0)])
        self.assertEqual([result[3][1], result[4][1]], [12, 0])

    def test_ambiguous_or_out_of_profile(self):
        changes = [lambda c: c["gen"][3].__setitem__(5, 1.07),
                   lambda c: c["gen"].append(gen(101, 10, 0, 3)),
                   lambda c: c["gen"][4].__setitem__(4, 100),
                   lambda c: c["gen"][3].__setitem__(3, float("inf")),
                   lambda c: c["gen"][2].__setitem__(7, 0),
                   lambda c: c.update(dcline=[[1, 2]])]
        for change in changes:
            case = fixture()
            change(case)
            with self.assertRaises(UnsupportedCase):
                prepare(case)

    def test_invalid_result(self):
        model = prepare(fixture())
        for values in ([], [(39, 0), (0, 0), (0, 0)], [(40, 0), (float("nan"), 0), (0, 0)]):
            with self.assertRaises(ValueError):
                model.source_results(values)


if __name__ == "__main__":
    unittest.main()
