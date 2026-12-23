"""Guard the advertised AC-only model at every numerical input boundary."""
import copy
import json
from pathlib import Path
import unittest

import numpy as np

from audit import evaluate
from powerio_input import to_arrays, verify_source_dclines
from regulation_audit.check import audit_state
from solver import solve
from system.study import run_study


class ConverterScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = json.loads(Path(__file__).with_name("two_bus.json").read_bytes())
        cls.nominal = solve(cls.base)
        cls.row = [1, 2, 1, 5, 5, 0, 0, 1, 1, 0, 10, -10, 10, -10, 10, 0, 0]

    def test_active_status_and_identity_reasons_agree(self):
        invalid = [(0, 42, "Unknown bus"), (2, 1, "Active MATPOWER dcline"),
                   (2, True, "Invalid MATPOWER dcline status"),
                   (2, 2, "Invalid MATPOWER dcline status")]
        for col, value, reason in invalid:
            with self.subTest(col=col, value=value):
                line = self.row.copy()
                line[col] = value
                case = {**self.base, "dcline": [line]}
                with self.assertRaisesRegex(ValueError, reason):
                    evaluate(case, self.nominal)
                result = solve(case)
                self.assertEqual(result["status"], "invalid_case")
                self.assertIn(reason, result["message"])
                report = audit_state(case, self.nominal)
                self.assertEqual(report["decision"], "indeterminate")
                self.assertEqual(report["reason"], result["message"])

    def test_offline_extension_preserves_state_and_source_hash(self):
        offline = self.row.copy()
        offline[2] = 0
        case = {**self.base, "dcline": [offline]}
        frozen = copy.deepcopy(case)
        req = {"loads": [1], "profiles": ["basic", "qlim"]}
        plain = run_study(self.base, req)
        extended = run_study(case, req)
        self.assertEqual(plain["runs"], extended["runs"])
        self.assertNotEqual(plain["case_sha256"], extended["case_sha256"])
        self.assertEqual(case, frozen)
        self.assertEqual(solve({**case, "dcline": np.asarray([offline])}), self.nominal)

    def test_active_extension_stays_in_study_and_intervention(self):
        req = {"loads": [1], "profiles": ["basic", "qlim"],
               "intervention": {"bus": 2, "shunt_mvar": -1}}
        report = run_study({**self.base, "dcline": [self.row]}, req)
        for row in report["runs"] + report["intervention"]["runs"]:
            self.assertEqual(row["status"], "input_error")
            self.assertFalse(row["converged"])
            self.assertIsNone(row["audit_passed"])
            self.assertIn("Active MATPOWER dcline", row["error"])
        self.assertTrue(all(not r["comparable"] for r in report["intervention"]["comparison"]))

    def test_native_declarations_require_emitted_converter_rows(self):
        for rhs in (b"[];", b"[  ]\nmpc.gen = [];", b"[]"):
            verify_source_dclines(b"% mpc.dcline = d;\nmpc.dcline = " + rhs, {})
        for rhs in (b"other;", b"[1 2 1];", b"[] + extra;"):
            with self.assertRaisesRegex(ValueError, "emitted no converter rows"):
                verify_source_dclines(b"mpc.dcline = " + rhs, {})
        verify_source_dclines(b"mpc.dcline = other;", {"dcline": [self.row]})

    def test_powerio_emitted_matrix_round_trip(self):
        prefix = "mpc.baseMVA = 100; mpc.bus = []; mpc.gen = []; mpc.branch = [];\n"
        text = prefix + "mpc.dcline = [" + " ".join(map(str, self.row)) + ";];"
        self.assertEqual(to_arrays(text)["dcline"], [self.row])
        self.assertEqual(to_arrays(prefix + "mpc.dcline = [];")["dcline"], [])
        self.assertNotIn("dcline", to_arrays(prefix + "% mpc.dcline = [];"))
        with self.assertRaisesRegex(ValueError, "literal MATPOWER dcline"):
            to_arrays(prefix + "mpc.dcline = other;")


if __name__ == "__main__":
    unittest.main()
