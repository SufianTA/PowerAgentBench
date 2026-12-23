from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import review

EXAMPLE = HERE / "example"


def read(name):
    return json.loads((EXAMPLE/(name+".json")).read_bytes())


def invoke(*args):
    completed = subprocess.run([sys.executable, str(HERE/"review.py"), *map(str,args)],
                               capture_output=True, text=True, check=False)
    return completed.returncode, json.loads(completed.stdout)


class ReviewTests(unittest.TestCase):
    def test_missing_terminal_ablation_uses_no_terminal_observations(self):
        state = read("new")
        del state["branch_to_mva"]
        row = {"case": read("case"), "solution": state, "profile": "basic"}
        self.assertEqual(review.physics_method(row,1e-6,True)["decision"], "indeterminate")
        self.assertEqual(review.physics_method(row,1e-6,False)["decision"], "accepted")

    def test_parallel_ports_and_benign_bus_permutation(self):
        row = {"case": read("case"), "solution": read("old"), "reference": read("new"), "profile": "basic"}
        verdicts = {k:f(row) for k,f in review.methods(1e-6).items()}
        self.assertEqual([verdicts[k]["decision"] for k in review.METHODS],
                         ["accepted","accepted","accepted","inconsistent"])
        loc = verdicts["physics"]["witness"]
        self.assertEqual((loc["location"],loc["expected"],loc["observed"],loc["unit"]),
                         ("branch:1:from",-1,-2,"MVAr"))
        row["solution"] = deepcopy(row["reference"])
        for field in ("bus_ids","vm_pu","va_deg","generation_by_bus_mva"):
            row["solution"][field].reverse()
        self.assertTrue(all(f(row)["decision"]=="accepted" for f in review.methods(1e-6).values()))

    def test_closed_loop_dc_scope(self):
        model = read("case")
        model["dcline"] = [[11,27,1,25,24,0,0,1,1,-100,100,-100,100,-100,100,1,0]]
        row = {"case":model,"solution":read("new"),"profile":"basic"}
        for terminal in (True,False):
            report = review.physics_method(row,1e-6,terminal)
            self.assertEqual(report["decision"],"indeterminate")
            self.assertIn("dcline",report["reason"])

    def test_diff_roundtrip_bundle(self):
        with TemporaryDirectory() as tmp:
            bundle = Path(tmp)/"bundle"
            args = ("diff", EXAMPLE/"case.json", EXAMPLE/"old.json", EXAMPLE/"case.json", EXAMPLE/"new.json",
                    "--old-profile","basic","--new-profile","basic","--bundle",bundle)
            code, result = invoke(*args)
            self.assertEqual((code,result["old"]["decision"],result["new"]["decision"]),(0,"inconsistent","accepted"))
            self.assertEqual(result["source_fields_changed"],[])
            for name,digest in json.loads((bundle/"input-digests.json").read_text()).items():
                self.assertEqual(hashlib.sha256((bundle/name).read_bytes()).hexdigest(), digest)
            self.assertEqual((bundle/"new_solution.json").read_bytes(), (EXAMPLE/"new.json").read_bytes())
            self.assertEqual(invoke(*args)[0],3)

    def test_wrong_reference_does_not_change_physics(self):
        with TemporaryDirectory() as tmp:
            ref = Path(tmp)/"ref.json"
            ref.write_text(json.dumps({"input_sha256":"0"*64,"solution":read("new")}))
            code, result = invoke("one",EXAMPLE/"case.json",EXAMPLE/"new.json","--profile","basic","--reference",ref)
            self.assertEqual(code,0)
            self.assertEqual(result["methods"]["voltage"]["decision"],"indeterminate")
            self.assertIn("digest",result["methods"]["voltage"]["reason"])

    def test_pair_same_source_matches_explicit_diff(self):
        direct = invoke("pair",EXAMPLE/"case.json",EXAMPLE/"old.json",EXAMPLE/"new.json",
                        "--profile","basic","--old-revision","first","--new-revision","second")
        explicit = invoke("diff",EXAMPLE/"case.json",EXAMPLE/"old.json",EXAMPLE/"case.json",EXAMPLE/"new.json",
                          "--old-profile","basic","--new-profile","basic",
                          "--old-revision","first","--new-revision","second")
        self.assertEqual(direct,explicit)

    def test_original_input_bytes_survive_invalid_envelope(self):
        with TemporaryDirectory() as tmp:
            raw = Path(tmp)/"state.json"
            bundle = Path(tmp)/"bundle"
            raw.write_text(json.dumps({"input_sha256":"not my case","solution":read("new")}))
            code, result = invoke("one",EXAMPLE/"case.json",raw,"--profile","basic","--bundle",bundle)
            self.assertEqual(code,3)
            self.assertIn("digest",result["methods"]["physics"]["reason"])
            self.assertEqual((bundle/"solution.json").read_bytes(), raw.read_bytes())

    def test_closed_loop_snapshot(self):
        with TemporaryDirectory() as tmp:
            cp = subprocess.run([sys.executable,str(HERE/"replay_rts24.py"),str(Path(tmp)/"evidence")],
                                capture_output=True, text=True)
            self.assertEqual(cp.returncode,0,cp.stderr)
            report = json.loads(cp.stdout)
            old = report["old"]["methods"]["physics"]
            terminal = old["worst_by_check"]["terminal"]
            self.assertEqual(terminal["source_buses"],[9,12])
            self.assertEqual(terminal["location"],"branch:15:to")
            self.assertAlmostEqual(terminal["absolute_residual"],69.7940941541,places=7)
            self.assertEqual(report["new"]["decision"],"accepted")


if __name__ == "__main__":
    unittest.main()
