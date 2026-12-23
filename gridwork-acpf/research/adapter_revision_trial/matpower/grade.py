"""Grade native states over the shipped HTTP boundary and compare identical-input revisions."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

system_root = Path(os.environ["AUDITOR_ROOT"]).resolve()
sys.path.insert(0, str(system_root))
from system.test_server import running_server

versions = {"7.1": "67975794a660ea4cf5c7e59204a336c7c1fcbb30",
            "8.1": "1a828c7af590714499284e36ee9c81273388c594"}
design = [("case6ww", "basic"), ("case6ww", "qlim"), ("case30Q", "basic"),
          ("case30Q", "qlim"), ("case2869pegase", "basic")]
out = Path(os.environ["TRIAL_OUT"])
def digest(data):
    return hashlib.sha256(data).hexdigest()

def post(port, raw):
    req = Request(f"http://127.0.0.1:{port}/api/regulation-audit", raw,
                  {"Content-Type": "application/json"})
    try:
        res = urlopen(req, timeout=90)
    except HTTPError as exc:
        res = exc
    with res:
        return res.status, json.load(res)

def main():
    rows, pairs = [], []
    with tempfile.TemporaryDirectory() as tmp, running_server(Path(tmp)/"audit.sqlite") as port:
        for name, profile in design:
            states, hashes = {}, {}
            for version in versions:
                prefix = out / f"{version}-{name}-{profile}"
                row = {"case": name, "profile": profile, "version": version,
                       "prediction": "accepted", "forecast_met": False}
                rows.append(row)
                error = Path(str(prefix)+".error")
                if error.exists():
                    row.update(decision="native_failure", reason=error.read_text()[:400])
                    continue
                raw = Path(str(prefix)+".json").read_bytes()
                body = json.loads(raw)
                case = body["case"]
                hashes[version] = digest(json.dumps(case, separators=(",", ":"), allow_nan=False).encode())
                status, report = post(port, raw)
                row.update(bus_count=len(case["bus"]), gen_count=len(case["gen"]), branch_count=len(case["branch"]),
                           case_sha256=hashes[version], request_sha256=digest(raw), http_status=status,
                           receipt_match=report.get("request_sha256") == digest(raw),
                           decision=report.get("decision"), pv_checked=report.get("pv_checked"),
                           failing_checks=report.get("failing_checks"), reason=report.get("reason"),
                           max_residuals=report.get("max_residuals"))
                row["forecast_met"] = status == 200 and row["receipt_match"] and row["decision"] == "accepted"
                Path(str(prefix)+".receipt.json").write_text(json.dumps(report,indent=2))
                states[version] = dict(zip(body["solution"]["bus_ids"],body["solution"]["vm_pu"],strict=True))
            pair = {"case": name, "profile": profile, "prediction_pu_lt": 1e-6, "forecast_met": False}
            pairs.append(pair)
            if len(states) == 2:
                a, b = states.values()
                if set(a) != set(b) or len(set(hashes.values())) != 1:
                    raise ValueError("Native adapter failed identity check")
                delta = max(abs(a[n]-b[n]) for n in a)
                pair.update(max_vm_difference_pu=delta, identical_case_sha256=True,
                            forecast_met=delta < pair["prediction_pu_lt"])
    result = {"service_revision":os.environ["SERVICE_REVISION"],"native_versions":versions,
              "cases_from":versions["8.1"],"rows":rows,"paired_voltage_magnitudes":pairs}
    (out/"matpower-summary.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("MATPOWER_TRIAL "+json.dumps(result,allow_nan=False),flush=True)
    return 0 if all(r["forecast_met"] for r in rows+pairs) else 1

if __name__ == "__main__":
    raise SystemExit(main())
