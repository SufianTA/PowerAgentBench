"""Exercise the published HTTP endpoint on a two-island system with known power totals."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from urllib.error import HTTPError

def run(auditor, revision):
    sys.path.insert(0, str(auditor.resolve()))
    from system.test_server import running_server
    off = [11,27,0,25,24,0,0,1,1,0,100,-20,20,-20,20,1,0]
    on = off.copy()
    on[2] = 1
    invalid = off.copy()
    invalid[2] = 2
    design = [
        ("absent",None,[40,40],"accepted"),
        ("empty",[],[40,40],"accepted"),
        ("offline",[off],[40,40],"accepted"),
        ("offline_with_transfer",[off],[65,16],"inconsistent"),
        ("online_transfer_omitted",[on],[40,40],"indeterminate"),
        ("online_transfer_accounted",[on],[65,16],"indeterminate"),
        ("second_row_online",[off,on],[40,40],"indeterminate"),
        ("unknown_status",[invalid],[40,40],"indeterminate"),
        ("truncated_row",[[11,27,0]],[40,40],"indeterminate"),
        ("not_a_matrix",{"status":0},[40,40],"indeterminate")
    ]
    rows = []
    with TemporaryDirectory() as tmp, running_server(Path(tmp)/"audit.sqlite") as port:
        for name, dc, powers, predicted in design:
            case = {"version":"2","baseMVA":100,"bus":[[n,3,40,10,0,0,1,1,0,230,1,1.1,0.9] for n in (11,27)],
                    "gen":[[n,40,10,100,-100,1,100,1,100,0] for n in (11,27)],"branch":[]}
            if dc is not None:
                case["dcline"] = dc
            solution = {"converged":True,"bus_ids":[11,27],"vm_pu":[1,1],"va_deg":[0,0],
                        "generation_by_bus_mva":[[p,10] for p in powers],"branch_from_mva":[],"branch_to_mva":[]}
            for profile in ("basic","qlim"):
                raw = json.dumps({"case":case,"solution":solution,"profile":profile},allow_nan=False).encode()
                digest = hashlib.sha256(raw).hexdigest()
                req = Request(f"http://127.0.0.1:{port}/api/regulation-audit", raw,
                              {"Content-Type":"application/json"})
                try:
                    res = urlopen(req,timeout=15)
                except HTTPError as exc:
                    res = exc
                with res:
                    status, report = res.status, json.load(res)
                correct = report.get("decision") == predicted
                if predicted == "indeterminate":
                    correct = correct and "dc" in report.get("reason","").lower()
                rows.append({"case":name,"profile":profile,"expected":predicted,"observed":report.get("decision"),
                             "reason":report.get("reason"),"failing_checks":report.get("failing_checks",[]),
                             "http_status":status,"request_sha256":digest,"receipt_match":report.get("request_sha256")==digest,
                             "original_forecast_met":correct and status==200 and report.get("request_sha256")==digest,
                             "expected_http_status":422 if predicted=="indeterminate" else 200,
                             "matched":correct and status==(422 if predicted=="indeterminate" else 200) and report.get("request_sha256")==digest})
    return {"service_revision":revision,"matched":sum(r["matched"] for r in rows),"planned":len(rows),"rows":rows}

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("auditor",type=Path)
    p.add_argument("service_revision")
    p.add_argument("result",type=Path)
    a = p.parse_args()
    result = run(a.auditor,a.service_revision)
    a.result.write_text(json.dumps(result,indent=2)+"\n")
    print("DC_TRIAL "+json.dumps(result),flush=True)
    sys.exit(0 if result["matched"]==result["planned"] else 1)
