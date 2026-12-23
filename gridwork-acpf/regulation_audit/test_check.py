from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from check import audit_state


def case_and_state(vm=1.05, target=1.05, qmin=-100, qmax=100):
    # Lossless two-bus x=0.1 pu, equal voltage angles. Closed-form end Q.
    qf = 1000 * (1-vm)
    qt = 1000 * vm * (vm-1)
    case = {"baseMVA": 100,
            "bus": [[10, 3, 0, 0, 0, 0, 1, 1, 0], [70, 2, 0, 0, 0, 0, 1, 1, 0]],
            "gen": [[10, 0, 0, 1, -1, 1, 100, 1],
                    [70, 0, 0, qmax, qmin, target, 100, 1]],
            "branch": [[10, 70, 0, .1, 0, 0, 0, 0, 0, 0, 1]]}
    state = {"converged": True, "bus_ids": [70, 10], "vm_pu": [vm, 1], "va_deg": [0, 0],
             "generation_by_bus_mva": [[0, qt], [0, qf]],
             "branch_from_mva": [[0, qf]], "branch_to_mva": [[0, qt]]}
    return case, state


class LocalVoltageControl(unittest.TestCase):
    def test_analytic_state_with_reordered_noncontiguous_ids(self):
        case, state = case_and_state()
        report = audit_state(case, state)
        self.assertEqual(report["decision"], "accepted", report)
        self.assertEqual(report["pv_checked"], 1)
        self.assertEqual(report["pv_checks"][0]["rule"], "at_target_requires_q_in_bounds")

    def test_both_wrong_bound_directions_with_closed_power_balance(self):
        for vm, lo, hi, expected in [(1.05, -100, 52.5, "upper_voltage_requires_qmin"),
                                     (.95, -47.5, 100, "lower_voltage_requires_qmax")]:
            case, state = case_and_state(vm, 1, lo, hi)
            report = audit_state(case, state)
            self.assertEqual(report["failing_checks"], ["local_pv_control"], report)
            self.assertEqual(report["witnesses"][0]["rule"], expected)
            self.assertEqual(report["witnesses"][0]["bus"], 70)

    def test_correctly_saturated_and_fixed_reactive_generator(self):
        case, state = case_and_state(1.05, 1, 52.5, 100)
        self.assertEqual(audit_state(case, state)["decision"], "accepted")
        case["gen"][1][3] = 52.5
        self.assertEqual(audit_state(case, state)["decision"], "accepted")
        self.assertEqual(audit_state(case, state, "basic")["failing_checks"], ["local_pv_control"])

    def test_exact_distance_to_nearest_allowed_mode(self):
        case, state = case_and_state(1.05, 1, -100, 52.5)
        row = audit_state(case, state)["witnesses"][0]
        # Reaching the correct target needs a 0.05 pu voltage move. Reaching
        # Qmin instead would require a much larger 1.525 pu reactive change.
        self.assertAlmostEqual(row["control_distance_linf_pu"], .05)
        self.assertTrue(row["nearest_admissible_mode"] in ("target", "at_qmax"))
        self.assertEqual(audit_state(case, state, tolerance=.051)["decision"], "accepted")

    def test_unbounded_pv_requires_target_and_produces_portable_json(self):
        case, state = case_and_state(qmin="-inf", qmax="+inf")
        accepted = audit_state(case, state)
        self.assertEqual(accepted["decision"], "accepted")
        check = accepted["pv_checks"][0]
        self.assertEqual((check["qmin_mvar"], check["qmax_mvar"]), ("-inf", "+inf"))
        self.assertEqual(check["nearest_admissible_mode"], "target")
        for target, expected in [(1, "above_target_without_qmin"), (1.10, "below_target_without_qmax")]:
            case["gen"][1][5] = target
            report = audit_state(case, state)
            self.assertEqual(report["failing_checks"], ["local_pv_control"])
            self.assertEqual(report["witnesses"][0]["rule"], expected)
            self.assertAlmostEqual(report["witnesses"][0]["control_distance_linf_pu"], .05)
            json.dumps(report, allow_nan=False)

    def test_one_sided_and_colocated_bounds(self):
        for vm, lo, hi in [(1.05, 52.5, "+inf"), (.95, "-inf", -47.5)]:
            case, state = case_and_state(vm, 1, lo, hi)
            self.assertEqual(audit_state(case, state)["decision"], "accepted")
        case, state = case_and_state(1.05, 1, 30, 45)
        case["gen"].append([70, 0, 0, "+inf", 22.5, 1, 100, 1])
        row = audit_state(case, state)["pv_checks"][0]
        self.assertTrue(row["passes"])
        self.assertEqual((row["qmin_mvar"], row["qmax_mvar"]), (52.5, "+inf"))

    def test_bound_sentinels_are_field_and_direction_specific(self):
        for column, value in [(3, "-inf"), (4, "+inf"), (3, None), (4, "inf"),
                              (3, float("inf")), (4, float("nan")), (5, "+inf")]:
            case, state = case_and_state()
            case["gen"][1][column] = value
            with self.subTest(column=column, value=value):
                self.assertEqual(audit_state(case, state)["decision"], "indeterminate")

    def test_colocated_limits_aggregate_and_offline_is_excluded(self):
        case, state = case_and_state(qmin=0, qmax=20)
        case["gen"].append([70, 0, 0, 40, 0, 1.05, 100, 1])
        case["gen"].append([70, 0, 0, -100, 300, .5, 100, 0])
        check = audit_state(case, state)["pv_checks"][0]
        self.assertEqual(check["qmax_mvar"], 60)
        self.assertTrue(check["passes"])
        self.assertEqual(check["source_generator_rows_1based"], [2, 3])
        case["gen"][2][5] = 1.04
        self.assertEqual(audit_state(case, state)["decision"], "indeterminate")

    def test_reporting_error_is_distinct_from_regulator_error(self):
        case, state = case_and_state()
        state["generation_by_bus_mva"][0][1] *= -1
        check = audit_state(case, state)
        self.assertEqual(check["failing_checks"], ["reported_generation_pu"])
        self.assertAlmostEqual(check["pv_checks"][0]["q_reconstructed_mvar"], 52.5)
        state["branch_to_mva"][0][1] *= -1
        self.assertIn("reported_terminal_powers_pu", audit_state(case, state)["failing_checks"])

    def test_zero_generation_bus_and_slack_reference_are_checked(self):
        case, state = case_and_state()
        case["bus"][1][1] = 1
        case["bus"][1][3] = -state["generation_by_bus_mva"][0][1]
        case["gen"].pop()
        state["generation_by_bus_mva"][0] = [10, 0]
        state["va_deg"] = [30, 30]
        report = audit_state(case, state)
        self.assertEqual(set(report["failing_checks"]), {"reported_generation_pu", "slack_angle_rad"})

    def test_invalid_or_missing_evidence_cannot_pass(self):
        case, state = case_and_state()
        for key, value in [("bus_ids", [10, 10]), ("vm_pu", [-1, 1]),
                           ("branch_from_mva", []), ("converged", False),
                           ("generation_by_bus_mva", [[0, float("nan")], [0, 1]])]:
            with self.subTest(key=key):
                self.assertEqual(audit_state(case, {**state, key: value})["decision"], "indeterminate")
        isolated = deepcopy(case)
        isolated["branch"][0][10] = 0
        self.assertEqual(audit_state(isolated, state)["decision"], "indeterminate")

    def test_cli_verifies_case_digest_and_returns_machine_decision(self):
        case, state = case_and_state(1.05, 1, -100, 52.5)
        with TemporaryDirectory() as tmp:
            c, s = Path(tmp) / "case.json", Path(tmp) / "solution.json"
            c.write_text(json.dumps(case))
            payload = {"solution": state, "profile": "qlim",
                       "input_sha256": hashlib.sha256(c.read_bytes()).hexdigest()}
            s.write_text(json.dumps(payload))
            cmd = [sys.executable, str(Path(__file__).with_name("check.py")), str(c), str(s)]
            run = subprocess.run(cmd, check=False, capture_output=True)
            self.assertEqual(run.returncode, 2)
            self.assertEqual(json.loads(run.stdout)["input_pairing"], "declared_hash_matched")
            c.write_bytes(c.read_bytes() + b" ")
            run = subprocess.run(cmd, check=False, capture_output=True)
            self.assertEqual(run.returncode, 3)
            self.assertIn("SHA-256", json.loads(run.stdout)["reason"])


if __name__ == "__main__":
    unittest.main()
