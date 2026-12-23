"""Cross-check scope decisions on MATPOWER's own nine-bus DC extension case."""
from pathlib import Path
import json
import os
from tempfile import TemporaryDirectory

from grade import digest, out, post, running_server

rows = []
fixed = os.environ["REQUIRE_DC_SCOPE"] == "1"
with TemporaryDirectory() as tmp, running_server(Path(tmp)/"dc.sqlite") as port:
    for enabled in (False, True):
        raw = (out/f"case9dc-{int(enabled)}.json").read_bytes()
        status, report = post(port, raw)
        receipt_match = report.get("request_sha256") == digest(raw)
        row = {"native_callback_enabled":enabled,"status":status,"decision":report.get("decision"),
               "failing_checks":report.get("failing_checks",[]),"reason":report.get("reason"),
               "request_sha256":digest(raw),"receipt_match":receipt_match}
        rows.append(row)
summary = {"service_revision":os.environ["SERVICE_REVISION"],"case":"t_case9_dcline",
           "native_solver":"MATPOWER 8.1","active_dc_rows":3,"rows":rows}
(out/"native-dc-summary.json").write_text(json.dumps(summary,indent=2)+"\n")
print("NATIVE_DC_TRIAL "+json.dumps(summary),flush=True)
if not all(r["receipt_match"] for r in rows):
    raise SystemExit("Missing matching HTTP receipt")
if fixed and not all(r["status"]==422 and r["decision"]=="indeterminate" and
                     "dcline" in (r["reason"] or "").lower() for r in rows):
    raise SystemExit("Incorrect scope on native DC-line case")
