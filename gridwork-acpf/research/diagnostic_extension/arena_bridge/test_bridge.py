"""End-to-end offline bridge regressions using independently known flat AC phasors."""
import copy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
import warnings
from bridge import measure
from example import bundle, SOURCE, write
from literal import parse_source, Unsupported


class BridgeTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.m = self.d/"teaching.m"
        self.m.write_bytes(SOURCE)
        self.z = self.d/"export.zip"

    def result(self, data, source=None):
        if source is not None:
            self.m.write_bytes(source)
        self.z.unlink(missing_ok=True)
        write(self.z, data)
        return measure(self.z,self.m)

    def test_original_uid_order_two_profiles_and_two_generators(self):
        for profile in ("pf-basic-v1","pf-qlim-v1"):
            with self.subTest(profile=profile):
                r=self.result(bundle(profile=profile))
                self.assertEqual(r["profile"],profile)
                self.assertEqual(r["binding"],"upload_sha256_and_case_sha256_matched")
                self.assertEqual(r["solvers"]["reference"]["source_review"]["decision"],"accepted")

    def test_swapped_parallel_row_values_have_a_physical_witness(self):
        data=bundle()
        key="reference/branch.csv"
        data[key]=data[key].replace("42-7-2,0,-2,0,-2","42-7-2,0,-1,0,-1").replace("42-7,0,-1,0,-1","42-7,0,-2,0,-2")
        r=self.result(data)["solvers"]["reference"]
        self.assertEqual(r["hosted_manifest"]["status"],"verified")
        self.assertEqual(r["source_review"]["decision"],"inconsistent")
        self.assertEqual(r["source_review"]["witness"]["quantity"],"terminal_Q")
        self.assertAlmostEqual(r["source_review"]["witness"]["absolute_residual"],1)

    def test_failed_platform_status_can_have_valid_source_physics(self):
        data=bundle()
        data["manifest.json"]["solvers"]["reference"]["status"]="failed"
        data["report.json"]["runs"][0]["status"]="failed"
        data["reference/verification.json"]["status"]="failed"
        row=self.result(data)["solvers"]["reference"]
        self.assertEqual(row["hosted_manifest"]["status"],"failed")
        self.assertEqual(row["source_review"]["decision"],"accepted")

    def test_bad_binding_and_model_scope(self):
        for kind in ("changed_bytes","restatement","powerio","unit","source_hash","count","roster","profile"):
            with self.subTest(kind=kind):
                data=bundle()
                report,manifest=data["report.json"],data["manifest.json"]
                source=SOURCE
                if kind=="changed_bytes":source+=b"% different exact input\n"
                if kind=="restatement":report["cases"][0]["bus_kinds_restated"]["pq_to_pv"]=1
                if kind=="powerio":report["provenance"]["powerio"]="unknown"
                if kind=="unit":manifest["units"]["q_to_mvar"]="per unit"
                if kind=="source_hash":report["cases"][0]["source_sha256"]="0"*64
                if kind=="count":report["cases"][0]["counts"]["gen"]-=1
                if kind=="roster":report["runs"].append(copy.deepcopy(report["runs"][0]))
                if kind=="profile":manifest["profile"]="unrecognized"
                r=self.result(data,source)
                self.assertEqual(r["bridge_status"],"indeterminate")
                self.assertEqual(r["solvers"]["reference"]["hosted_manifest"]["status"],"verified")
                self.assertEqual(r["solvers"]["reference"]["source_review"]["decision"],"indeterminate")

    def test_missing_duplicate_nonfinite_or_wrong_identity(self):
        for kind in ("uid","bus_duplicate","reversed","column_duplicate","missing_table","nonfinite","invalid_status","wrong_run","nonconverged","offline"):
            with self.subTest(kind=kind):
                data=bundle()
                bus,gen,line="reference/bus.csv","reference/gen.csv","reference/branch.csv"
                if kind=="uid":data[gen]=data[gen].replace("bus-42-2","bus-42-232")
                if kind=="bus_duplicate":data[bus]+="7,1,0\n"
                if kind=="reversed":data[line]=data[line].replace("42-7-2,","7-42-2,")
                if kind=="column_duplicate":data[bus]=data[bus].replace("va_deg","vm_pu")
                if kind=="missing_table":del data[line]
                if kind=="nonfinite":data[bus]=data[bus].replace("7,1,0","7,nan,0")
                if kind=="invalid_status":data["reference/verification.json"]["status"]="failed"
                if kind=="wrong_run":data["reference/summary.json"]["run_id"]="some_other_run"
                if kind=="nonconverged":
                    data["manifest.json"]["solvers"]["reference"]["termination"]="nonconverged"
                    data["report.json"]["runs"][0]["termination"]="nonconverged"
                if kind=="offline":data[gen]+="bus-7-2,3,0\n"
                r=self.result(data)["solvers"]["reference"]
                self.assertEqual(r["source_review"]["decision"],"indeterminate")

    def test_literal_grammar_rejects_computed_or_extended_case(self):
        for suffix in (b"mpc.bus(:,2) = 1;", b"mpc.scale = 2;", b"mpc.dcline = [];", b"mpc.baseMVA = 20;", b"if 0\nend"):
            with self.subTest(suffix=suffix):
                src=SOURCE+suffix
                r=self.result(bundle(source=src),src)
                self.assertEqual(r["solvers"]["reference"]["source_review"]["decision"],"indeterminate")
        with self.assertRaises(Unsupported):parse_source(SOURCE.replace(b"0 .2 .02",b"0 (1/5) .02"))
        c=parse_source(SOURCE.replace(b"42 3",b"42, 3")+b"\nend\n")
        self.assertEqual(c["baseMVA"],100)

    def test_duplicate_zip_entries_rejected(self):
        write(self.z,bundle())
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",UserWarning)
            with ZipFile(self.z,"a") as z:z.writestr("manifest.json","{}")
        self.assertEqual(measure(self.z,self.m)["reason"],"Ambiguous duplicate ZIP member")

    def test_cli_output_path_errors_preserve_existing_receipt(self):
        write(self.z, bundle())
        existing = self.d / "prior receipt.json"
        sentinel = b"prior receipt\r\n\x00\xff"
        existing.write_bytes(sentinel)
        missing_parent = self.d / "missing" / "receipt.json"
        for output, diagnostic in ((existing, "already exists"), (missing_parent, "cannot write receipt")):
            with self.subTest(output=output):
                result = subprocess.run(
                    [sys.executable, str(Path(__file__).with_name("bridge.py")),
                     str(self.z), str(self.m), "--output", str(output)],
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertEqual(len(result.stderr.splitlines()), 1)
                self.assertIn(f"--output {output}", result.stderr)
                self.assertIn(diagnostic, result.stderr)
        self.assertEqual(existing.read_bytes(), sentinel)
        self.assertFalse(missing_parent.exists())

    def test_cli_exit_codes_and_content(self):
        def cli():
            p=subprocess.run([sys.executable,str(Path(__file__).with_name("bridge.py")),str(self.z),str(self.m)],
                             check=False,capture_output=True,text=True)
            return p.returncode,json.loads(p.stdout)
        write(self.z,bundle())
        self.assertEqual(cli()[0],0)
        data=bundle()
        data["reference/branch.csv"]=data["reference/branch.csv"].replace("42-7,0,-1,0,-1","42-7,0,3,0,-1")
        self.result(data)
        self.assertEqual(cli()[0],2)
        self.m.write_bytes(SOURCE+b"% another file")
        rc,r=cli()
        self.assertEqual(rc,3)
        self.assertEqual(r["solvers"]["reference"]["hosted_manifest"]["status"],"verified")
        self.assertNotIn("teaching-reference",json.dumps(r))


if __name__=="__main__":
    unittest.main()
