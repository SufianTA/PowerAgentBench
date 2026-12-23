"""Input-only positive, boundary and abstention controls for the active power budget."""
import unittest
from screen import screen


def source(*, pd="100", injection="20", gs="0", r="0.01", x="0.1", tap="0", phase="0",
           state="1", gstatus="1", main_max="30", extra="", tail="", ref="3"):
    return f"""function mpc = example
mpc.version = '2';
mpc.baseMVA = 100;
mpc.bus = [
1 {ref} 0 0 {gs} 0 1 1 0 110 1 1.1 0.9;
2 2 {pd} 0 0 0 1 1 0 110 1 1.1 0.9;
];
mpc.gen = [
1 10 0 20 -20 1 100 {gstatus} {main_max} 0;
1 12 0 20 -20 1 100 1 20 0;
2 {injection} 0 20 -20 1 100 1 100 0;
2 999 0 20 -20 1 100 0 1000 0;
];
mpc.branch = [
1 2 {r} {x} 0 0 0 0 {tap} {phase} {state} -360 360;
{extra}
];
{tail}
""".encode()


class BudgetTests(unittest.TestCase):
    def test_distinct_policies_and_offline_rows(self):
        record=screen(source())
        self.assertEqual(record["all_reference_flexible"]["minimum_shortage_mw"],"30")
        self.assertEqual(record["first_reference_flexible"]["minimum_shortage_mw"],"38")
        self.assertEqual(record["offline_generators"],1)

    def test_signed_load_and_exact_decimal_boundary(self):
        self.assertEqual(screen(source(pd="-40"))["negative_pd_buses"],1)
        self.assertEqual(screen(source(pd="-40"))["all_reference_flexible"]["verdict"],"inconclusive")
        a=screen(source(pd="70.00000000001"))["all_reference_flexible"]
        self.assertEqual(a["minimum_shortage_mw"],"0.00000000001")
        self.assertEqual(screen(source(pd="70"))["all_reference_flexible"]["verdict"],"inconclusive")

    def test_first_available_source_and_unused_rows(self):
        rec=screen(source(gstatus="0"))
        self.assertEqual([g["source_row"] for g in rec["reference_units"]],[2])
        self.assertEqual(rec["first_reference_flexible"]["minimum_shortage_mw"],"60")
        self.assertEqual(rec["first_reference_flexible"],rec["all_reference_flexible"])

    def test_real_loss_sign_with_phase_tap_and_zero_resistance(self):
        base=screen(source())["all_reference_flexible"]["minimum_shortage_mw"]
        for values in (dict(tap="1.1",phase="-35",x="-0.3"),dict(r="0"),dict(gs="3.5"),
                       dict(extra="1 2 -7 0.1 0 0 0 0 0 0 0 -360 360;")):
            self.assertEqual(screen(source(**values))["all_reference_flexible"]["minimum_shortage_mw"],base)

    def test_unsupported_model_inputs(self):
        for values in (dict(gs="-0.1"),dict(r="-0.1"),dict(r="0",x="0"),dict(tap="-1"),
                       dict(state="0"),dict(ref="4"),dict(main_max="-1"),dict(state="2"),
                       dict(tail="mpc.dcline = [1 2];"),dict(tail="mpc.bus(1,3)=100;"),
                       dict(tail="f(mpc);"),dict(pd="Inf"),dict(pd="1e-500")):
            with self.subTest(values=values):
                self.assertEqual(screen(source(**values))["status"],"unassessed")

    def test_uniqueness_and_reference(self):
        raw=source()
        for changed in (raw.replace(b"2 2 100 0",b"1 2 100 0"),raw.replace(b"2 2 100 0",b"2 3 100 0"),
                        raw.replace(b"1 3 0 0",b"1 1 0 0"),
                        raw.replace(b"1 100 1 30 0",b"1 100 0 30 0").replace(b"1 100 1 20 0",b"1 100 0 20 0")):
            self.assertEqual(screen(changed)["status"],"unassessed")
