"""Controlled mutations of a three-bus numerical state. No hosted REF inputs."""
import copy
import unittest

from ref_physics import evaluate


def control():
    keys = ("p_from_mw", "q_from_mvar", "p_to_mw", "q_to_mvar")
    flows = {"1-2": (16.402999994,-12.9913811515,-16.3242961791,12.4285173930),
             "2-3": (36.3242961805,32.1157757700,-35.8940779344,-30.8160802607),
             "1-3": (29.2799831972,8.0161193364,-29.1059220664,-7.1839197335)}
    return {"bus": {k: dict(vm_pu=v, va_deg=a) for k, v, a in
                    (("1",1.035,0), ("2",1.055,-1.7652064379), ("3",1.01143377376,-3.75405738177))},
            "branch": {k: dict(zip(keys, x)) for k,x in flows.items()},
            "gen": {"bus-1": dict(p_mw=0, q_mvar=0),
                    "bus-1-2": dict(p_mw=45.6829831912, q_mvar=-4.9752618151),
                    "bus-2-2": dict(p_mw=28, q_mvar=49.5442931630)}}


class SourceEquations(unittest.TestCase):
    def test_global_angle_and_complete_machine_permutation(self):
        state = control()
        for v in state["bus"].values():
            v["va_deg"] += 390
        self.assertTrue(evaluate("ref_offline_first", state)["passes_1e_6_pu"])
        g = state["gen"]
        g["bus-1"], g["bus-1-2"] = g["bus-1-2"], g["bus-1"]
        self.assertTrue(evaluate("ref_online_first", state)["passes_1e_6_pu"])

    def test_identical_bad_exports_fail_source_checks(self):
        original = control()
        for table, row, field, delta, diagnostic in [
            ("branch","2-3","q_to_mvar",1,"max_terminal_component_gap_mw_or_mvar"),
            ("gen","bus-1","p_mw",1,"offline_abs_p_mw"),
            ("bus","3","va_deg",1,"max_bus_active_gap_mw")]:
            with self.subTest(diagnostic=diagnostic):
                state = copy.deepcopy(original)
                state[table][row][field] += delta
                report = evaluate("ref_offline_first", state)
                self.assertGreater(report[diagnostic], 0.9)
                self.assertFalse(report["passes_1e_6_pu"])
