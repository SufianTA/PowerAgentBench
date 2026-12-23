"""Check independent two-bus AC readings with the native converter validator."""
import cmath
import copy
import math
import unittest

import numpy as np
import pandapower as pp
from pandapower.converter.pypower.from_ppc import from_ppc, validate_from_ppc


def solved_case():
    # Prescribe both bus voltages. Compute the load and both line ends directly
    # from S = V * conj(I) for a branch with no shunt, tap or phase shift.
    base_mva = 100.0
    reactance = 0.1
    v_from = 1 + 0j
    v_to = cmath.rect(0.98, -0.02)
    current = (v_from - v_to) / (1j * reactance)
    s_from = base_mva * v_from * current.conjugate()
    s_to = -base_mva * v_to * current.conjugate()
    return {
        "version": "2", "baseMVA": base_mva,
        "bus": np.array([
            [1, 3, 0, 0, 0, 0, 1, abs(v_from), 0, 110, 1, 1.1, .9],
            [2, 1, -s_to.real, -s_to.imag, 0, 0, 1, abs(v_to),
             math.degrees(cmath.phase(v_to)), 110, 1, 1.1, .9],
        ], dtype=float),
        "gen": np.array([
            [1, s_from.real, s_from.imag, 100, -100, abs(v_from), base_mva, 1, 100, -100],
        ], dtype=float),
        "branch": np.array([
            [1, 2, 0, reactance, 0, 100, 100, 100, 0, 0, 1, -360, 360,
             s_from.real, s_from.imag, s_to.real, s_to.imag],
        ], dtype=float),
    }


class GeneratorReadings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = solved_case()
        cls.net = from_ppc(copy.deepcopy(cls.reference), f_hz=60, validate_conversion=False)
        pp.runpp(cls.net, init="flat", calculate_voltage_angles=True, tolerance_mva=1e-10,
                 numba=False, lightsim2grid=False)
        if not cls.net.converged:
            raise RuntimeError("two-bus power flow did not converge")

    def test_clean(self):
        self.assertTrue(validate_from_ppc(self.reference, self.net))

    def check_changed_reading(self, table, field):
        results = self.net[table]
        index, = results.index
        original = results.at[index, field]
        try:
            results.at[index, field] = original + 1.0
            self.assertFalse(validate_from_ppc(self.reference, self.net),
                             f"validator accepted +1 in {table}.{field}")
        finally:
            results.at[index, field] = original
        self.assertTrue(validate_from_ppc(self.reference, self.net))

    def test_generator_p(self):
        self.check_changed_reading("res_ext_grid", "p_mw")

    def test_generator_q(self):
        self.check_changed_reading("res_ext_grid", "q_mvar")

    def test_branch_p(self):
        self.check_changed_reading("res_line", "p_from_mw")


if __name__ == "__main__":
    unittest.main()
