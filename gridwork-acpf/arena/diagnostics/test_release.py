import copy
import unittest

from release import diff


class ReleaseComparisonTests(unittest.TestCase):
    def setUp(self):
        self.base = {
            "threshold": 1e-4,
            "source_sha256": {"small": "first-source"},
            "records": [{
                "case": "small", "profile": "basic", "solver": "sample",
                "result": "match", "field_counts": {}, "peaks": {},
                "unit_q": 0, "unit_p": 0, "summary_sha256": "summary",
                "file_hashes": {"bus.parquet": "first-bundle"},
            }],
        }

    def test_unchanged_copy(self):
        self.assertEqual(diff(self.base, copy.deepcopy(self.base)), [])

    def test_source_changes_take_precedence_over_a_different_result(self):
        other = copy.deepcopy(self.base)
        other["source_sha256"]["small"] = "different-source"
        other["records"][0]["result"] = "field_difference"
        self.assertEqual(diff(self.base, other)[0]["change"], "case_changed")

    def test_verdict_diagnostics_and_byte_changes_are_distinct(self):
        for key, value, expected in [
            ("result", "field_difference", "comparison_changed"),
            ("unit_q", 2, "diagnostics_changed"),
            ("file_hashes", {"bus.parquet": "other-bytes"}, "bundle_changed"),
        ]:
            with self.subTest(key=key):
                other = copy.deepcopy(self.base)
                other["records"][0][key] = value
                self.assertEqual(diff(self.base, other)[0]["change"], expected)

    def test_removed_and_added_runs(self):
        empty = {**self.base, "records": []}
        self.assertEqual(diff(empty, self.base)[0]["change"], "added")
        self.assertEqual(diff(self.base, empty)[0]["change"], "removed")

    def test_duplicate_keys_and_tolerance_changes_are_rejected(self):
        with self.assertRaises(ValueError):
            diff(self.base, {**self.base, "records": self.base["records"] * 2})
        with self.assertRaises(ValueError):
            diff(self.base, {**self.base, "threshold": 0.01})

    def test_missing_case_identity_is_visible(self):
        other = {**self.base, "source_sha256": {}}
        self.assertEqual(diff(other, self.base)[0]["change"], "source_identity_unknown")
