"""Synthetic negative controls for input binding, identity and numerical comparisons."""
from copy import deepcopy
import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from check import compare, extract, FIELDS, HASHES, outcomes, physical_units


def case(name="q30_ab"):
    record = {
        "name": name, "profile": "pf-qlim-v1", "counts":{"bus":2,"branch":1,"gen":3},
        "source_sha256":HASHES[name],
    }
    a = {
        "present":True, "status":"verified","termination":"converged",
        "bus":{"1":{"vm_pu":1,"va_deg":0},"2":{"vm_pu":1.0316407745153529,"va_deg":5.562584150579374}},
        "branch":{"1-2":dict(zip(FIELDS["branch"], [-40,-10.713075057054766,40,15.000000000000036]))},
        "gen":{"bus-1":{"p_mw":20,"q_mvar":0},"bus-2-2":{"p_mw":15,"q_mvar":5},
               "bus-2-3":{"p_mw":25,"q_mvar":40}},
    }
    if name=="q30_ba":
        a["gen"]["bus-2-2"],a["gen"]["bus-2-3"] = a["gen"]["bus-2-3"],a["gen"]["bus-2-2"]
    record["engines"] = {e:deepcopy(a) for e in ("matpower","pandapower")}
    return record


class Checks(unittest.TestCase):
    def test_one_sided_archive_and_metadata_allowlist(self):
        src=case()
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"one_engine.zip"
            with ZipFile(p,"w") as z:
                z.writestr("manifest.json",json.dumps({"profile":"pf-qlim-v1","generated":"2026-12-24T00:00:00Z"}))
                z.writestr("report.json",json.dumps({
                    "upload":{"sha256":HASHES["q30_ab"],"bytes":377,"filename":"DO_NOT_PUBLISH"},
                    "cases":[{"source_sha256":HASHES["q30_ab"],"counts":src["counts"]}],
                    "provenance":{"powerio":"0.12.5","private_metadata":"DO_NOT_PUBLISH"},
                    "runs":[{"solver":"matpower","profile":"pf-qlim-v1","solver_version":"8.1","iterations":3,
                             "status":"verified","termination":"converged","run_id":"DO_NOT_PUBLISH"}]}))
                for table,fields in FIELDS.items():
                    buf=io.StringIO()
                    writer=csv.DictWriter(buf,fieldnames=[table,*fields])
                    writer.writeheader()
                    for key,val in src["engines"]["matpower"][table].items():
                        writer.writerow({table:key,**val})
                    z.writestr(f"matpower/{table}.csv",buf.getvalue())
            record=extract(p)
            self.assertNotIn("DO_NOT_PUBLISH",json.dumps(record))
            self.assertEqual(record["engines"]["pandapower"],{"present":False})
            out=outcomes({"q30_ab":record})
            self.assertTrue(out["reactive_limit_reference"]["q30_ab.matpower"]["unit_q_match"])
            self.assertEqual(out["comparisons"]["q30_ab.between_engines"],{"available":False})

    def test_reject_misbound_archive(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"sample.zip"
            with ZipFile(p,"w") as z:
                z.writestr("report.json",json.dumps({
                    "upload":{"sha256":HASHES["q30_ab"],"bytes":377},
                    "cases":[{"source_sha256":HASHES["q30_ba"]}]}))
                z.writestr("manifest.json",json.dumps({"profile":"pf-qlim-v1"}))
            with self.assertRaisesRegex(ValueError,"Input hash"):
                extract(p)

    def test_wrap_and_voltage_gauge(self):
        r=case()["engines"]
        b=r["pandapower"]["bus"]
        b["2"]["va_deg"]+=360
        diff=compare("q30_ab",r["matpower"],"q30_ab",r["pandapower"])
        self.assertLess(diff["va_deg"],1e-12)
        for v in b.values():v["va_deg"]+=30
        diff=compare("q30_ab",r["matpower"],"q30_ab",r["pandapower"])
        self.assertAlmostEqual(diff["va_deg"],30)
        self.assertLess(diff["relative_va_deg"],1e-12)
        b["2"]["va_deg"]+=0.25
        self.assertAlmostEqual(compare("q30_ab",r["matpower"],"q30_ab",r["pandapower"])["relative_va_deg"],0.25)

    def test_wrong_branch_identity_rejected(self):
        r=case()
        branch=r["engines"]["pandapower"]["branch"]
        branch["2-1"]=branch.pop("1-2")
        out=outcomes({"q30_ab":r})
        self.assertIn("oriented branch",out["unassessed_coordinates"]["q30_ab.pandapower"])
        self.assertFalse(out["comparisons"]["q30_ab.between_engines"]["available"])

    def test_terminal_swap_preserves_detection(self):
        r=case()
        f=r["engines"]["pandapower"]["branch"]["1-2"]
        f["p_from_mw"],f["p_to_mw"]=f["p_to_mw"],f["p_from_mw"]
        o=outcomes({"q30_ab":r})
        self.assertEqual(o["comparisons"]["q30_ab.between_engines"]["p_from_mw"],80)
        self.assertFalse(o["reactive_limit_reference"]["q30_ab.pandapower"]["electrical_match"])

    def test_generator_identity_and_permutation(self):
        a,b=case(),case("q30_ba")
        out=outcomes({"q30_ab":a,"q30_ba":b})
        self.assertEqual(out["comparisons"]["q30_ab.vs.q30_ba.matpower"]["q_mvar"],0)
        g=b["engines"]["pandapower"]["gen"]
        g["bus-2-2"]["q_mvar"],g["bus-2-3"]["q_mvar"]=g["bus-2-3"]["q_mvar"],g["bus-2-2"]["q_mvar"]
        out=outcomes({"q30_ba":b})["reactive_limit_reference"]["q30_ba.pandapower"]
        self.assertTrue(out["electrical_match"])
        self.assertFalse(out["unit_q_match"])
        self.assertEqual(out["reference_gaps"]["max_machine_q_mvar"],35)
        g["bus-2-2"]["p_mw"],g["bus-2-3"]["p_mw"]=g["bus-2-3"]["p_mw"],g["bus-2-2"]["p_mw"]
        unbound=outcomes({"q30_ba":b})["reactive_limit_reference"]["q30_ba.pandapower"]
        self.assertFalse(unbound["unit_identity_consistent_with_scheduled_p"])
        self.assertIsNone(unbound["unit_q_match"])

    def test_missing_and_divergent_engines(self):
        for absent in ({"present":False},{"present":True,"termination":"not_converged"},
                       {"present":True,"termination":"converged","status":"unverified"}):
            with self.subTest(absent=absent):
                r=case()
                r["engines"]["pandapower"]=absent
                out=outcomes({"q30_ab":r})
                self.assertEqual(out["comparisons"]["q30_ab.between_engines"],{"available":False})
                self.assertEqual(set(out["reactive_limit_reference"]),{"q30_ab.matpower"})

    def test_ref_source_gen_names(self):
        # Exact PowerIO identities in the immutable native reference input map.
        a,b,c=({"p_mw":v,"q_mvar":0} for v in (0,41,28))
        g={"bus-1":a,"bus-1-2":b,"bus-2-2":c}
        self.assertEqual(physical_units("ref_offline_first",g),{"offline":a,"online_ref":b,"online_pv":c})
        g["bus-1"],g["bus-1-2"]=g["bus-1-2"],g["bus-1"]
        self.assertEqual(physical_units("ref_online_first",g),{"offline":a,"online_ref":b,"online_pv":c})
        g["bus-2-3"]=g.pop("bus-2-2")
        self.assertIsNone(physical_units("ref_online_first",g))

    def test_hosted_q30_unique_slack_spelling(self):
        g=case()["engines"]["matpower"]["gen"]
        original=physical_units("q30_ab",g)
        g["bus-1-2"]=g.pop("bus-1")
        self.assertEqual(physical_units("q30_ab",g),original)
        g["bus-7"]=g.pop("bus-1-2")
        self.assertIsNone(physical_units("q30_ab",g))

    def test_unrecognized_machine_namespace_abstains(self):
        r=case()
        g=r["engines"]["pandapower"]["gen"]
        g["unmapped"]=g.pop("bus-2-3")
        out=outcomes({"q30_ab":r})
        self.assertIn("unassessed",out["reactive_limit_reference"]["q30_ab.pandapower"])
        self.assertIn("gen_unassessed",out["comparisons"]["q30_ab.between_engines"])
        self.assertEqual(out["comparisons"]["q30_ab.between_engines"]["vm_pu"],0)


if __name__=="__main__":
    unittest.main()
