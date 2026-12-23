import tempfile
import unittest
from pathlib import Path
from arena_pair import compare, bridge
from make_pair import example, members


class HostedPair(unittest.TestCase):
    def run_pair(self, files, raw=None, names=("reference","altered-export")):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"teaching.m"
            archive=Path(tmp)/"results.zip"
            source.write_bytes(example.SOURCE if raw is None else raw)
            example.write(archive,files)
            return compare(archive,source,*names)

    def test_bound_comparison_and_parallel_identity(self):
        r=self.run_pair(members())
        self.assertEqual(r["full_source_review"],{"reference":"accepted","altered-export":"inconsistent"})
        p=r["peak"]
        self.assertEqual((p["row"],p["side"],p["unit"]),(2,"to","MVAr"))
        self.assertAlmostEqual(p["right_export_residual"],2.5)
        self.assertAlmostEqual(p["reported_gap"],-2.5)
        self.assertAlmostEqual(p["state_term"],0.)

    def test_qualified_bus_labels_bind_both_runs(self):
        labeled=example.SOURCE+b"mpc.bus_name = {\n'Bus 42';\n'Bus 7';\n};\n"
        r=self.run_pair(members(labeled),labeled)
        self.assertEqual(r["source_reader_version"],"powerarena-bus-name-reader/1.1.0")
        self.assertAlmostEqual(r["peak"]["right_export_residual"],2.5)
        modified=labeled+b"mpc.bus(1,3) = 1;\n"
        with self.assertRaises(bridge.Unsupported):
            self.run_pair(members(modified),modified)

    def test_declared_precision_used_on_requested_side(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"s.m"
            source.write_bytes(example.SOURCE)
            archive=Path(tmp)/"r.zip"
            example.write(archive,members())
            r=compare(archive,source,"reference","altered-export",right_resolution=(0,0,0,.1))
            self.assertEqual(set(r["precision"]),{"right"})
            self.assertEqual(r["precision"]["right"]["by_unit"]["MVAr"]["resolved_above_threshold"],1)

    def test_archive_binding_rejections(self):
        with self.assertRaises(bridge.Unsupported):
            self.run_pair(members(),example.SOURCE+b" ")
        with self.assertRaises(bridge.Unsupported):
            self.run_pair(members(),names=("reference","reference"))
        for name in ("absent-run","changed-run","units","duplicate-uid"):
            files=members()
            if name=="absent-run":
                files["report.json"]["runs"].pop()
            elif name=="changed-run":
                files["altered-export/summary.json"]["run_id"]="wrong"
            elif name=="units":
                files["manifest.json"]["units"]["va_deg"]="radians"
            else:
                files["altered-export/branch.csv"]=files["altered-export/branch.csv"].replace("42-7-2","42-7")
            with self.subTest(name=name), self.assertRaises(bridge.Unsupported):
                self.run_pair(files)


if __name__=="__main__":
    unittest.main()
