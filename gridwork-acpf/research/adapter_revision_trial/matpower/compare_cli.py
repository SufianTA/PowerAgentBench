"""Run PowerGrid's shipped CLI, compare against native MATPOWER, submit its state to the HTTP auditor."""
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from grade import design, digest, out, post, running_server, system_root

def by_bus(solution, field):
    return dict(zip(solution["bus_ids"], solution[field], strict=True))

def power_gap(a, b):
    if len(a) != len(b):
        raise ValueError("Different terminal row counts")
    return max((abs(complex(*v)-complex(*w)) for v,w in zip(a,b,strict=True)), default=0)

def main():
    rows = []
    with TemporaryDirectory() as temp, running_server(Path(temp)/"cli.sqlite") as port:
        for name, profile in design:
            native = json.loads((out/f"8.1-{name}-{profile}.json").read_bytes())
            case = native["case"]
            native_state = native["solution"]
            raw_case = json.dumps(case,separators=(",",":"),allow_nan=False).encode()
            cp = subprocess.run([sys.executable,str(system_root/"run.py"),"-","--profile",profile],
                                input=raw_case,capture_output=True,timeout=180)
            row = {"case":name,"profile":profile,"cli_exit_code":cp.returncode,"forecast_met":False,
                   "input_sha256":digest(raw_case),"native_reference":"MATPOWER 8.1"}
            rows.append(row)
            if not cp.stdout:
                row["error"] = cp.stderr.decode(errors="replace")[:500]
                continue
            envelope = json.loads(cp.stdout)
            (out / f"gridwork-{name}-{profile}.json").write_bytes(cp.stdout)
            state = envelope["solution"]
            row.update(solver_sha256=envelope.get("solver_sha256"),solver_status=state.get("status"),
                       iterations=state.get("iterations"), case_receipt_match=envelope.get("input_sha256")==digest(raw_case))
            if not state.get("converged"):
                row["reason"] = state.get("reason",state.get("message"))
                continue
            raw = json.dumps({"case":case,"solution":state,"profile":profile},allow_nan=False).encode()
            status, report = post(port,raw)
            row.update(http_status=status,decision=report.get("decision"),reason=report.get("reason"),
                       failing_checks=report.get("failing_checks"),http_receipt_match=report.get("request_sha256")==digest(raw))
            vm, ref_vm = by_bus(state,"vm_pu"), by_bus(native_state,"vm_pu")
            if vm.keys() != ref_vm.keys():
                raise ValueError("Different bus IDs")
            row["max_vm_gap_pu"] = max(abs(vm[k]-ref_vm[k]) for k in vm)
            row["max_terminal_complex_gap_pu"] = max(power_gap(state[k],native_state[k])
               for k in ("branch_from_mva","branch_to_mva"))/case["baseMVA"]
            row["forecast_met"] = bool(cp.returncode==0 and status==200 and row["decision"]=="accepted" and
                row["case_receipt_match"] and row["http_receipt_match"] and
                row["max_vm_gap_pu"] < 1e-6 and row["max_terminal_complex_gap_pu"] < 1e-5)
    result = {"service_revision":os.environ["SERVICE_REVISION"],"rows":rows}
    (out/"powergrid-cli-summary.json").write_text(json.dumps(result,indent=2)+"\n")
    print("GRIDWORK_NATIVE_COMPARE "+json.dumps(result),flush=True)
    return 0 if all(r["forecast_met"] for r in rows) else 1

if __name__ == "__main__":
    raise SystemExit(main())
