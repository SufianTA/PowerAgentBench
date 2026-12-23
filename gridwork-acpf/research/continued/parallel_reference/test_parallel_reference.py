import copy
import unittest
from parallel_reference import UnsupportedCase, prepare, prepare_parallel


def unit(bus, p, lo, hi, status=1, vg=1):
    return [bus,p,0,hi,lo,vg,100,status,200,-50]


def fixture():
    return {"version":"2", "baseMVA":100, "bus":[[50,3],[10,2],[6,1]], "branch":[],
            "gen":[unit(50,3,-1,1,0,1.17),unit(10,7,-4,4),unit(50,10,-2,4),
                   unit(6,1,-1,1),unit(50,14,1,1),unit(50,16,0,6)]}


class ReferenceCases(unittest.TestCase):
    def test_frozen_baseline_and_allocation(self):
        case = fixture()
        previous = copy.deepcopy(case)
        with self.assertRaises(UnsupportedCase):
            prepare(case)
        model = prepare_parallel(case, enforce_q_limits=True)
        self.assertEqual(case, previous)
        self.assertEqual([r[0] for r in model.case["gen"]], [50,10,6])
        output = model.source_results([(52,5),(7,1),(1,1)],solved_reference_bus=50,reference_q_stages=[5])
        self.assertEqual(output, [(0,0),(7,1),(22,1),(1,1),(14,1),(16,3)])

    def test_order_changes_recipient_only(self):
        case = fixture()
        case["gen"][2],case["gen"][5] = case["gen"][5],case["gen"][2]
        model=prepare_parallel(case,enforce_q_limits=True)
        r=model.source_results([(52,5),(7,1),(1,1)],solved_reference_bus=50,reference_q_stages=[5])
        self.assertEqual([r[i] for i in (2,4,5)], [(28,3),(14,1),(10,1)])
        self.assertEqual(sum(r[i][0] for i in (2,4,5)), 52)

    def test_limits_and_reassignment(self):
        for q in (-2,-1,-1+1e-8,11-1e-8,11,12):
            with self.subTest(q=q), self.assertRaises(UnsupportedCase):
                m=prepare_parallel(fixture(),enforce_q_limits=True)
                m.source_results([(52,q),(7,1),(1,1)],solved_reference_bus=50,reference_q_stages=[q])
        m=prepare_parallel(fixture(),enforce_q_limits=False)
        self.assertEqual(sum(q for _,q in m.source_results([(52,12),(7,0),(1,0)],solved_reference_bus=50)),12)
        with self.assertRaises(UnsupportedCase):
            m.source_results([(52,1),(7,1),(1,1)],solved_reference_bus=10)

    def test_zero_range_allocates_equal_excess_only_in_unlimited_profile(self):
        case=fixture()
        for i,q in ((2,1),(4,2),(5,-1)): case["gen"][i][3:5]=[q,q]
        m=prepare_parallel(case,enforce_q_limits=False)
        r=m.source_results([(52,8),(7,1),(1,1)],solved_reference_bus=50)
        self.assertEqual([r[i][1] for i in (2,4,5)], [3,4,1])
        with self.assertRaises(UnsupportedCase):
            prepare_parallel(case,enforce_q_limits=True).source_results([(52,2),(7,1),(1,1)],solved_reference_bus=50,reference_q_stages=[2])

    def test_require_complete_trace_and_reject_earlier_reference_violation(self):
        m=prepare_parallel(fixture(),enforce_q_limits=True)
        for trace in (None, [], [4], [float("nan"),5], [12,5]):
            with self.subTest(trace=trace), self.assertRaises(UnsupportedCase):
                m.source_results([(52,5),(7,1),(1,1)],solved_reference_bus=50,reference_q_stages=trace)
        out=m.source_results([(52,5),(7,1),(1,1)],solved_reference_bus=50,reference_q_stages=[3,4,5])
        self.assertEqual(out[2],(22,1))

    def test_source_refusals(self):
        for change in [lambda c:c["gen"][4].__setitem__(5,1.05),
                       lambda c:c["gen"][4].__setitem__(3,float("inf")),
                       lambda c:c["gen"][4].__setitem__(4,5),
                       lambda c:c["gen"][4].extend([0,1]),
                       lambda c:c.update(dcline=[[1,2]]),
                       lambda c:c["bus"][1].__setitem__(1,3),
                       lambda c:c["gen"].append(unit(10,4,-2,2,1,1.07))]:
            case=fixture();change(case)
            with self.assertRaises(UnsupportedCase): prepare_parallel(case,enforce_q_limits=True)
        with self.assertRaises(UnsupportedCase):
            prepare_parallel(fixture(),enforce_q_limits=1)

    def test_one_reference_matches_original_basic(self):
        case=fixture()
        case["gen"]=[r for i,r in enumerate(case["gen"]) if i not in (4,5)]
        standard=prepare(case); new=prepare_parallel(case,enforce_q_limits=False)
        self.assertEqual(standard.case,new.case)
        readings=[(12,16),(7,0),(1,0)]
        self.assertEqual(new.source_results(readings,solved_reference_bus=50),standard.source_results(readings))
