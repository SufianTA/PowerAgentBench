"""Constructed table controls only. These data are not hosted executions."""
from collections import Counter
import os
from pathlib import Path
import unittest

from rts73 import read_reference, score, SOURCE, TERMINALS


def fixture(e):
    state=e["state"]
    gen_counts=Counter(state["gen_bus"])
    branch_counts=Counter(map(tuple,state["branches"]))
    host={"status":"verified","termination":"converged","bus":{},"gen":{},"branch":{}}
    for b,vm,va in zip(state["bus_ids"],state["vm"],state["va"],strict=True):
        host["bus"][str(b)]={"vm_pu":vm,"va_deg":va+360}
    for i,(b,(p,q)) in enumerate(zip(state["gen_bus"],state["gen"],strict=True),1):
        key=f"bus-{b}-{i}" if gen_counts[b]>1 else f"bus-{b}"
        host["gen"][key]={"p_mw":p,"q_mvar":q}
    for i,((f,t),values) in enumerate(zip(state["branches"],state["terminal"],strict=True),1):
        key=f"{f}-{t}-{i}" if branch_counts[f,t]>1 else f"{f}-{t}"
        host["branch"][key]=dict(zip(TERMINALS,values,strict=True))
    return {"source_sha256":SOURCE,"source_bytes":49873,"profile":"pf-qlim-v1",
            "counts":{"bus":73,"gen":99,"branch":120},"engines":{"fixture":host}}


class ConstructedControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        default=Path(__file__).resolve().parents[3]/"continued/redispatch_control/evidence.json.gz"
        cls.e=read_reference(Path(os.environ.get("RTS73_EVIDENCE",default)))

    def setUp(self):
        self.rec=fixture(self.e)
        self.row=self.rec["engines"]["fixture"]

    def outputs(self):
        return score(self.rec,self.e)["fixture"]

    def test_witness_at_wrap_with_parallelism(self):
        out=self.outputs()
        self.assertIs(out["against_limited_matpower"]["electrical_match"], True)
        self.assertEqual(out["against_opf"]["compared_branch_rows"],120)
        self.assertEqual(out["bus123"]["source_row33_interval_mvar"],["-25.0","124.7946274070148163"])
        self.assertIsNone(out["bus123"]["source_row33_q_mvar"])
        self.assertEqual(out["bus123"]["assignments_consistent_with_fixed_pg"],2)

    def test_terminal_orientation_and_multiplicity(self):
        k=next(k for k in self.row["branch"] if k.startswith("115-121"))
        self.row["branch"][k]["p_from_mw"]+=1
        self.assertIs(self.outputs()["against_opf"]["electrical_match"],False)
        self.row["branch"]["121-115-27"]=self.row["branch"].pop(k)
        self.assertIsNone(self.outputs()["against_opf"]["electrical_match"])

    def test_reported_total_and_ambiguous_unit_labels(self):
        self.row["gen"]["bus-123-33"]["q_mvar"]=5
        out=self.outputs()["bus123"]
        self.assertNotEqual(out["source_row33_interval_mvar"][1],"124.7946274070148163")
        self.row["gen"]["bus-123-3"]=self.row["gen"].pop("bus-123-33")
        self.assertIsNone(self.outputs()["bus123"]["source_row33_q_mvar"])
        self.assertEqual(self.outputs()["bus123"]["row33_q_candidates_if_pg_schedule_preserved_mvar"],[5])
        self.row["gen"]["bus-123-3"]["p_mw"]=155
        self.assertEqual(self.outputs()["bus123"]["row33_q_candidates_if_pg_schedule_preserved_mvar"],[])

    def test_missing_profile_and_reference_identity(self):
        self.rec["profile"]="pf-basic-v1"
        with self.assertRaises(ValueError):
            self.outputs()
        self.rec["profile"]="pf-qlim-v1"
        self.row["status"]="failed"
        self.assertFalse(self.outputs()["assessed"])
