"""PowerArena reviewer fixture for oriented transformer taps on IEEE RTS-24."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
ARCHIVES = ROOT / "research/adapter_revision_trial/upstream"
SOURCE_SHA = "54240353e30ea27261103fdb355900cc663bb2531e8c273ec58c8cb930947333"

def audit(case_path, candidate_path):
    process = subprocess.run([sys.executable, str(ROOT/"adapter_review/review.py"), "one",
                              str(case_path), str(candidate_path), "--profile", "basic"],
                             capture_output=True, text=True, timeout=60, check=False)
    if process.returncode not in (0, 2, 3):
        raise RuntimeError(process.stderr[-500:])
    return json.loads(process.stdout)

def grade(case_path, state_path):
    report = audit(case_path, state_path)
    output = {"source_decision":report["decision"]}
    if report["decision"] == "indeterminate":
        output.update(reason=report.get("reason"), agrees_with_hosted_reference=False)
        return output
    state = json.loads(state_path.read_bytes())
    vm9 = dict(zip(state["bus_ids"],state["vm_pu"],strict=True))[9]
    q78 = state["branch_from_mva"][10][1]
    output.update(bus9_vm_pu=vm9, line_7_to_8_sending_q_mvar=q78,
                  agrees_with_hosted_reference=bool(report["decision"]=="accepted" and
                      abs(vm9-1.0013346909)<=1e-6 and abs(q78-26.83960738)<=1e-3))
    return output

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--candidate",type=Path,help="Aligned converter result under the declared basic profile")
    args=cli.parse_args()
    with ZipFile(ARCHIVES/"native-receipts.zip") as ar:
        base=json.loads(ar.read("3.5.6.json"))
    case=base["cases"]["case24_ieee_rts"]
    canonical=json.dumps(case,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    if hashlib.sha256(canonical).hexdigest()!=SOURCE_SHA:
        raise ValueError("Source case changed")
    if case["branch"][10][:2]!=[7,8]:
        raise ValueError("Reference branch identity changed")
    with TemporaryDirectory() as tmp:
        directory=Path(tmp)
        case_path=directory/"case.json"
        case_path.write_bytes(canonical)
        if args.candidate:
            result=grade(case_path,args.candidate)
            print(json.dumps(result,indent=2))
            return 0 if result["agrees_with_hosted_reference"] else 2
        with ZipFile(ARCHIVES/"diagnostic-receipts.zip") as ar:
            fixed=json.loads(ar.read("3.5.6.json"))["controls"]
        examples={"direct":next(r["solution"] for r in base["states"] if
                                r["network"]=="case24_ieee_rts" and r["profile"]=="basic"),
                  "tap_corrected":next(r["solution"] for r in fixed if r["profile"]=="basic"
                                    and r["controls"]=={"tap":True,"aggregate_pv":False})}
        grades={}
        for label,state in examples.items():
            path=directory/(label+".json")
            path.write_text(json.dumps(state,allow_nan=False))
            grades[label]=grade(case_path,path)
        print(json.dumps(grades,indent=2))
        return 0 if (grades["direct"]["source_decision"]=="inconsistent" and
                     not grades["direct"]["agrees_with_hosted_reference"] and
                     grades["tap_corrected"]["agrees_with_hosted_reference"]) else 1

if __name__=="__main__":
    raise SystemExit(main())
