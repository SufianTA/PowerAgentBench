"""Counterfactual localization, reference provenance, completeness and immutability."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from test_review import EXAMPLE, invoke, read
from review import encode, physics_method, sha
from restoration import explain


def fresh():
    case, ref = read("case"), read("new")
    return {"id":"unit","case":case,"profile":"basic","solution":deepcopy(ref),
            "reference":ref,"reference_case_sha256":sha(encode(case))}


def run(row,limit=12):
    return explain(row,1e-6,limit,lambda obj:physics_method(obj,1e-6,True),sha(encode(row["case"])))


def identified(report):
    return [[(f["location"],f["quantity"]) for f in group["fields"]] for group in report["repair_sets"]]


class RestorationTests(unittest.TestCase):
    def test_healthy_state_does_not_infer_a_cause_even_without_reference(self):
        r = fresh()
        del r["reference"]
        self.assertEqual(run(r)["status"], "already_accepted")

    def test_phasor_intervention_identifies_the_modified_input_when_terminal_witness_differs(self):
        r = fresh()
        r["solution"]["vm_pu"][1] = 1.003
        snapshot = deepcopy(r)
        out = run(r)
        self.assertEqual(out["decision"],"inconsistent")
        self.assertEqual(out["status"],"single_restoration")
        self.assertEqual(identified(out),[[("bus:27","vm_pu")]])
        self.assertEqual(out["implementation_cause"],"unestablished")
        self.assertEqual(r,snapshot)

    def test_two_channels_and_permuted_bus_arrays(self):
        r = fresh()
        r["solution"]["branch_to_mva"][1][0] += .4
        r["solution"]["generation_by_bus_mva"][0][1] += .7
        for name in ("bus_ids","vm_pu","va_deg","generation_by_bus_mva"):
            r["reference"][name].reverse()
        out = run(r)
        self.assertEqual(out["status"],"joint_restoration")
        self.assertEqual(set(identified(out)[0]),{("bus:11","q_mvar"),("branch:2:to","p_mw")})
        self.assertEqual(out["restoration_evaluations"],3)

    def test_multiple_minimum_sets_are_preserved(self):
        r = fresh()
        r["solution"]["vm_pu"][1] += 2e-8
        r["solution"]["branch_from_mva"][0][1] += .00009
        out = run(r)
        self.assertEqual(out["status"],"ambiguous_restorations",out)
        self.assertEqual(identified(out),[[("bus:27","vm_pu")],[("branch:1:from","q_mvar")]])

    def test_capacity_and_three_field_abstention(self):
        r = fresh()
        r["solution"]["vm_pu"][1] += .002
        r["solution"]["branch_from_mva"][0][1] += .1
        r["solution"]["branch_to_mva"][0][0] += 1
        self.assertEqual(run(r,2)["status"],"search_budget")
        out = run(r)
        self.assertEqual((out["status"],out["restoration_evaluations"]),("no_restoration",6))

    def test_missing_invalid_or_unbound_reference_does_not_change_candidate(self):
        for scenario in ("missing","invalid","unbound","wrong source","wrong profile"):
            r=fresh()
            r["solution"]["vm_pu"][1] += .02
            if scenario=="missing": r["reference"]=None
            if scenario=="invalid": r["reference"]["converged"]=False
            if scenario=="unbound": del r["reference_case_sha256"]
            if scenario=="wrong source": r["reference_case_sha256"]="x"
            if scenario=="wrong profile": r["reference_profile"]="qlim"
            out=run(r)
            self.assertEqual((out["decision"],out["status"],out["repair_sets"]),
                             ("inconsistent","reference_unavailable",[]))

    def test_candidate_missing_data_and_angle_wrap(self):
        r = fresh()
        del r["solution"]["branch_to_mva"]
        self.assertEqual(run(r)["status"],"candidate_indeterminate")
        r = fresh()
        r["solution"]["va_deg"][1] += 360
        r["solution"]["branch_from_mva"][1][0] += 3
        self.assertEqual(identified(run(r)),[[("branch:2:from","p_mw")]])

    def test_cli_bound_envelope_hashes_raw_input_and_preserves_evidence(self):
        with TemporaryDirectory() as tmp:
            directory=Path(tmp)
            r=fresh()
            r["solution"]["va_deg"][1]+=1
            (directory/"candidate.json").write_text(json.dumps(r["solution"]))
            raw=(EXAMPLE/"case.json").read_bytes()
            wrapped={"solution":r["reference"],"input_sha256":hashlib.sha256(raw).hexdigest(),"profile":"basic"}
            (directory/"ref.json").write_text(json.dumps(wrapped))
            code, out=invoke("explain",EXAMPLE/"case.json",directory/"candidate.json","--profile","basic",
                             "--reference",directory/"ref.json","--bundle",directory/"evidence")
            self.assertEqual((code,out["status"]),(2,"single_restoration"))
            self.assertEqual(identified(out),[[("bus:27","va_deg")]])
            self.assertEqual((directory/"evidence"/"reference.json").read_bytes(),(directory/"ref.json").read_bytes())

    def test_tampered_reference_receipt_fails_closed(self):
        with TemporaryDirectory() as tmp:
            ref=Path(tmp)/"reference.json"
            ref.write_text(json.dumps({"solution":read("new"),"input_sha256":"bad"}))
            code, out=invoke("explain",EXAMPLE/"case.json",EXAMPLE/"old.json","--profile","basic",
                             "--reference",ref,"--reference-case-sha256",sha(encode(read("case"))))
            self.assertEqual((code,out["status"]),(2,"reference_unavailable"))
