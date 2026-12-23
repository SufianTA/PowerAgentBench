"""Verify physical sign conventions and identity joins on a synthetic two-bus circuit."""
import io
import math
import unittest
from zipfile import ZipFile

from compare_hosted_rts import independent, load_hosted


def fixture():
    # V1=1, V2=.9, R=1 yields exactly +10 MW from and -9 MW to on a 100 MVA base.
    return {"baseMVA": 100, "bus": [[1, 3, 0, 0, 0, 0, 1, 1, 0, 138], [2, 1, 9, 0, 0, 0, 1, .9, 0, 138]],
            "gen": [[1, 10, 0, 99, -99, 1, 100, 1, 100, 0]],
            "branch": [[1, 2, 1, 0, 0, 99, 99, 99, 0, 0, 1, -360, 360]]}


def exported(branch_label="1-2", receiving=-9, generator_label="bus-1"):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as z:
        z.writestr("matpower/bus.csv", "bus,vm_pu,va_deg\n2,0.9,0\n1,1,0\n")
        z.writestr("matpower/gen.csv", f"gen,p_mw,q_mvar\n{generator_label},10,0\n")
        z.writestr("matpower/branch.csv", "branch,p_from_mw,q_from_mvar,p_to_mw,q_to_mvar\n" +
                   f"{branch_label},10,0,{receiving},0\n")
    return ZipFile(buffer)


class ComparisonTests(unittest.TestCase):
    def test_matches_by_bus_id_and_reconstructs_both_ends(self):
        with exported() as z:
            solution = load_hosted(z, "matpower", fixture())
        self.assertEqual(solution["bus_ids"], [1, 2])
        assessment = independent(fixture(), solution)
        for key in ("max_terminal_component_pu", "max_nodal_component_pu"):
            self.assertLess(assessment[key], 1e-14)

    def test_correctly_detects_terminal_sign_error(self):
        with exported(receiving=9) as z:
            solution = load_hosted(z, "matpower", fixture())
        self.assertTrue(math.isclose(independent(fixture(), solution)["max_terminal_component_pu"], .18))

    def test_rejects_unknown_directed_branch_or_generator(self):
        for options in ({"branch_label": "2-1"}, {"generator_label": "bus-2"}):
            with self.subTest(options=options), exported(**options) as z, self.assertRaises(ValueError):
                load_hosted(z, "matpower", fixture())


if __name__ == "__main__":
    unittest.main()
