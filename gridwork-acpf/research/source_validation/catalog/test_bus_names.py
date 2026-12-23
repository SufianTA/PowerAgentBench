"""Boundaries of a single post-census, research-only source grammar extension."""
import unittest

import study
from bus_names_v1 import parse_bus_names
from literal import Unsupported, parse_source


CORE = """function mpc = example
mpc.version = '2';
mpc.baseMVA = 100;
mpc.bus = [1 3 0 0 0 0 1 1 0 1 1 1.1 0.9];
mpc.gen = [1 0 0 9 -9 1 100 1 9 0];
mpc.branch = [1 1 0 .1 0 0 0 0 0 0 0 -360 360];
"""
LABELS = "mpc.bus_name = {\n  'A''s station';\n};\n"


class Names(unittest.TestCase):
    def test_optional_metadata(self):
        original = parse_source(CORE.encode())
        for s in [CORE, CORE + LABELS, CORE + LABELS + "% comment\nend;\n"]:
            self.assertEqual(parse_bus_names(s.encode()), original)

    def test_rejects(self):
        variants = [
            LABELS.replace("'A''s station'", "upper('x')"),
            LABELS.replace("'A''s station'", "'a' 'b'"),
            LABELS.replace("'A''s station'", "'a;b'"),
            LABELS.replace("'A''s station'", "'a%b'"),
            LABELS.replace("'A''s station';", "'a';\n'b';"),
            LABELS.replace("'A''s station';", ""),
            LABELS.replace("\n};", "\x1c};"),
            LABELS.replace("};", ""),
            LABELS + LABELS, LABELS + "x = 1;", LABELS + "mpc.bus(1, 2) = 1;",
            LABELS + "mpc.dcline = [1 1 1];", "mpc.dcline = [1 1 1];\n" + LABELS,
            "mpc.gentype = {'X'};\n" + LABELS, LABELS + "%{\nend;\n%}\n",
            "end\n" + LABELS,
        ]
        for suffix in variants:
            with self.subTest(suffix=suffix), self.assertRaises(Unsupported):
                parse_bus_names((CORE + suffix).encode())


if __name__ == "__main__":
    unittest.main()
