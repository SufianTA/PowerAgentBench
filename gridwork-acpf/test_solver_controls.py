"""Numerical tests with analytical references. Run python -m unittest discover."""
import cmath
import math
import unittest

from solver import solve


def bus(i, kind, p=0, q=0, vm=1., angle=0.):
    return [i, kind, p, q, 0, 0, 1, vm, angle, 230, 1, 1.1, .9]


def generator(i, vm, qmin=-1000, qmax=1000):
    return [i, 0, 0, qmax, qmin, vm, 100, 1, 1000, -1000]


def line(i, j, x):
    return [i, j, 0, x, 0, 0, 0, 0, 0, 0, 1, -360, 360]


class SolverControls(unittest.TestCase):
    def test_tapped_phase_shifter_with_charging_and_bus_shunt(self):
        # Recover a manufactured receiving-terminal phasor from its implied load.
        v1 = cmath.rect(1.04, math.radians(10))
        v2 = cmath.rect(.97, math.radians(-4))
        tap = cmath.rect(1.08, math.radians(7))
        current = (v1/tap - v2) / complex(.03,.22)
        sending = 100 * v1 * ((current + .03j * v1/tap)/tap.conjugate()).conjugate()
        receiving = 100 * v2 * (-current + .03j*v2).conjugate()
        load = -receiving - complex(2,-3)*abs(v2)**2
        pq = bus(51,1,load.real,load.imag)
        pq[4:6] = [2,3]
        branch = line(20,51,.22)
        branch[2:5], branch[8:10] = [.03,.22,.06], [1.08,7]
        case = {"baseMVA":100,"bus":[bus(20,3,vm=1.04,angle=10),pq],
                "gen":[generator(20,1.04)],"branch":[branch]}
        result = solve(case)
        self.assertTrue(result["converged"],result)
        self.assertAlmostEqual(result["vm_pu"][1],.97,places=8)
        self.assertAlmostEqual(result["va_deg"][1],-4,places=7)
        for key, known in (("branch_from_mva", sending),("branch_to_mva", receiving)):
            self.assertLess(abs(complex(*result[key][0])-known),1e-6)

    def test_upper_and_lower_initial_violations_release_the_lower_bound(self):
        # At fixed targets, Q2=145.6 > 100 and Q3=-127.4 < -126.
        # The final solution holds Q2 at its aggregate limit, and bus 3 is PV.
        case = {"baseMVA":100,
                "bus":[bus(1,3),bus(2,2,vm=1.04),bus(3,2,vm=.98)],
                "gen":[generator(1,1),generator(2,1.04,qmax=40),
                       generator(2,1.04,qmax=60),generator(3,.98,qmin=-126)],
                "branch":[line(1,2,.2),line(1,3,.2),line(2,3,.05)]}
        basic, limited = solve(case), solve(case, enforce_q_limits=True)
        self.assertTrue(basic["converged"],basic)
        self.assertTrue(limited["converged"],limited)
        self.assertAlmostEqual(basic["generation_by_bus_mva"][1][1],145.6,places=8)
        self.assertAlmostEqual(basic["generation_by_bus_mva"][2][1],-127.4,places=8)
        self.assertEqual(limited["reactive_limited_bus_ids"],[2])
        self.assertAlmostEqual(limited["generation_by_bus_mva"][1][1],100,places=6)
        self.assertAlmostEqual(limited["vm_pu"][2],.98,places=8)
        # Q2/100 = V2(5(V2-1) + 20(V2-.98)) = 1.
        v2_expected = (24.6+math.sqrt(24.6**2+100))/50
        self.assertAlmostEqual(limited["vm_pu"][1],v2_expected,places=8)
        self.assertGreater(limited["generation_by_bus_mva"][2][1],-126)
        capped = solve(case, enforce_q_limits=True, max_iterations=1)
        self.assertFalse(capped["converged"])
        self.assertLessEqual(capped["iterations"],1)

    def test_disconnected_reference_policy(self):
        case = {"baseMVA":100,"bus":[bus(1,3),bus(20,1)],
                "gen":[generator(1,1)],"branch":[]}
        self.assertEqual(solve(case)["status"],"missing_reference")
        case["bus"][1][1] = 4
        self.assertTrue(solve(case)["converged"])
        case["bus"][1][1] = 3
        case["gen"].append(generator(20,1))
        self.assertTrue(solve(case)["converged"])


if __name__ == "__main__":
    unittest.main()
