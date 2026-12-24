"""Reproduce derived public results from the December 23 hosted observations."""
import json
import os
from pathlib import Path
import unittest
from check import BYTES, HASHES, ENGINES, check_recomputed, outcomes
from rts73 import read_reference, score


HERE=Path(__file__).resolve().parent


class PublishedReceipts(unittest.TestCase):
    def test_ten_hosted_outputs(self):
        data=json.loads((HERE/"ledger.json").read_bytes())
        records=data["records"]
        self.assertEqual(set(records),set(HASHES))
        for name,rec in records.items():
            self.assertEqual(rec["source_sha256"], HASHES[name])
            self.assertEqual(rec["source_bytes"], BYTES[name])
            self.assertEqual(rec["profile"],"pf-basic-v1" if name.startswith("ref_") else "pf-qlim-v1")
            self.assertEqual(set(rec["engines"]),set(ENGINES))
            for eng,row in rec["engines"].items():
                self.assertEqual(row["status"],"verified")
                self.assertEqual(row["termination"],"converged")
        check_recomputed(outcomes(records),{k:v for k,v in data.items() if k!="records"})

    def test_redispatch_witness_scores(self):
        default=HERE.parents[2]/"continued/redispatch_control/evidence.json.gz"
        evidence=read_reference(Path(os.environ.get("RTS73_EVIDENCE",default)))
        data=json.loads((HERE/"ledger.json").read_bytes())
        public=json.loads((HERE/"rts73-measured.json").read_bytes())
        check_recomputed(score(data["records"]["rts73_redispatched"],evidence), public)
