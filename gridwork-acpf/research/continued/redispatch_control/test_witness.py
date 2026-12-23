"""Independent elementary circuit and decision controls for the AC witness checker."""

import unittest
from witness import validate


def fixture():
    # Unit phasors, x=1 on 100 MVA, ideal +90 degree tap. KCL yields
    # S_from=-100+j100, S_to=100+j100. Bus 1 has a 3 MW / +5 Mvar shunt
    # and a 2+j7 MVA load. A generator at each bus supplies the balance.
    bus=[[1,3,2,7,3,5,1,1,0,110,1,1.1,.9],[2,2,0,0,0,0,1,1,0,110,1,1.1,.9]]
    gen=[[1,-95,102,200,-200,1,100,1,200,-200],[2,100,100,200,-200,1,100,1,200,-200],
         [2,0,0,200,-200,1,100,0,200,-200]]
    line=[[1,2,0,1,0,200,0,0,1,90,1,-20,20]]
    src={"baseMVA":100,"bus":bus,"gen":gen,"branch":line}
    state={"bus_ids":[1,2],"vm":[1,1],"va":[0,0],"gen_bus":[1,2,2],"gen":[[-95,102],[100,100],[0,0]],
           "branches":[[1,2]],"terminal":[[-100,100,100,100]]}
    return src,state


class Witness(unittest.TestCase):
    def test_signed_phase_tap_and_shunt(self):
        original,state=fixture()
        self.assertTrue(validate(original,state)["passes"])
        # Separate real-ratio control solves the same per-unit branch with x=.5,
        # a 2:1 real tap, and both complex bus voltages still equal to one.
        original["branch"][0][3]=.5
        original["branch"][0][8:10]=[2,0]
        state["terminal"]=[[0,-50,0,100]]
        state["gen"]=[[5,-48],[0,100],[0,0]]
        self.assertTrue(validate(original,state)["passes"])

    def test_reject_perturbed_fields(self):
        examples=[
           ("terminal_equation_pu",lambda o,s:s["terminal"][0].__setitem__(2,103)),
           ("bus_balance_p_pu",lambda o,s:s["gen"][0].__setitem__(0,-94)),
           ("bus_balance_q_pu",lambda o,s:o["bus"][0].__setitem__(5,4)),
           ("voltage_bound_pu",lambda o,s:o["bus"][0].__setitem__(12,1.01)),
           ("gen_p_bound_pu",lambda o,s:o["gen"][0].__setitem__(9,-94)),
           ("gen_q_bound_pu",lambda o,s:o["gen"][1].__setitem__(3,99)),
           ("offline_gen_pq_pu",lambda o,s:s["gen"][2].__setitem__(1,1)),
           ("branch_mva_excess_pu",lambda o,s:o["branch"][0].__setitem__(5,141)),
           ("branch_angle_excess_deg",lambda o,s:o["branch"][0].__setitem__(11,1)),
        ]
        for field,change in examples:
            with self.subTest(field=field):
                src,st=fixture()
                change(src,st)
                out=validate(src,st)
                self.assertFalse(out["passes"])
                self.assertGreater(out["maxima"][field],1e-5)

    def test_missing_or_nonfinite_rows(self):
        original,state=fixture()
        state["vm"][0]=float("nan")
        with self.assertRaises(ValueError):validate(original,state)
        original,state=fixture();state["gen"].pop()
        with self.assertRaises(AssertionError):validate(original,state)
