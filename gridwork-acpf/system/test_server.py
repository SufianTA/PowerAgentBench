"""End-to-end state, recovery and HTTP tests. Run from gridwork-acpf."""
import contextlib
import http.client
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
CASE = json.loads((ROOT/"two_bus.json").read_text())
PAYLOAD = {"name": "Two-bus sweep", "case": CASE,
           "request": {"loads": [0.9, 1.0, 1.1], "profiles": ["basic", "qlim"]}}


def request(port, method, route, body=None, headers=None):
    headers = dict(headers or {})
    if isinstance(body, dict):
        body = json.dumps(body).encode()
        headers.setdefault("Content-Type", "application/json")
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request(method, route, body=body, headers=headers)
        res = conn.getresponse()
        raw = res.read()
        data = json.loads(raw) if res.headers.get_content_type() == "application/json" else raw
        return res.status, data, res.headers
    finally:
        conn.close()


def wait_for(port, job, statuses):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        status, row, _ = request(port, "GET", "/api/studies/" + job)
        if status == 200 and row["status"] in statuses:
            return row
        time.sleep(0.03)
    raise AssertionError(f"Study {job} did not reach {statuses}")


@contextlib.contextmanager
def running_server(database, *, blocked=False, max_pending=16):
    # The interrupted-job fixture makes a worker stop inside the injected
    # runner. Production restarts use the actual server CLI and study solver.
    if blocked:
        code = (
            "import sys,threading; from pathlib import Path; "
            "from system.server import StudyStore,StudyHTTP; "
            "s=StudyStore(sys.argv[1],int(sys.argv[2]),runner=lambda c,r:threading.Event().wait()); "
            "h=StudyHTTP(('127.0.0.1',0),s,Path(sys.argv[1]).parent); "
            "print('PowerGrid ready at http://127.0.0.1:'+str(h.server_port),flush=True); h.serve_forever()"
        )
        cmd = [sys.executable, "-c", code, str(database), str(max_pending)]
    else:
        cmd = [sys.executable, "system/server.py", "--database", str(database),
               "--port", "0", "--max-pending", str(max_pending)]
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    if os.name == "nt" and sys.prefix != sys.base_prefix:
        # Launch the interpreter directly. Killing a Windows venv launcher
        # leaves its child process alive, invalidating a crash-recovery test.
        cmd[0] = sys._base_executable
        env["PYTHONPATH"] = os.pathsep.join(str(Path(p).resolve()) for p in sys.path if p)
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                   stderr=errors, text=True)
        try:
            lines = queue.Queue()
            threading.Thread(target=lambda: lines.put(process.stdout.readline()), daemon=True).start()
            line = lines.get(timeout=15).strip()
            if not line.startswith("PowerGrid ready at "):
                errors.seek(0)
                raise RuntimeError(f"server startup failed: {errors.read(1000)!r}")
            yield urlsplit(line.split()[-1]).port
        finally:
            process.terminate()
            try:
                process.wait(timeout=6)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            process.stdout.close()


class ApiTests(unittest.TestCase):
    def test_regulation_audit_handles_valid_wrong_direction_and_incomplete_states(self):
        from solver import solve
        case = {"baseMVA": 100,
                "bus": [[10, 3, 0, 0, 0, 0, 1, 1, 0, 230, 1, 1.2, .8],
                        [70, 2, 0, 0, 0, 0, 1, 1.05, 0, 230, 1, 1.2, .8]],
                "gen": [[10, 0, 0, 1000, -1000, 1, 100, 1, 1000, -1000],
                        [70, 0, 0, 100, -100, 1.05, 100, 1, 1000, -1000]],
                "branch": [[10, 70, 0, .1, 0, 0, 0, 0, 0, 0, 1, -360, 360]]}
        solution = solve(case, enforce_q_limits=True)
        payload = {"case": case, "profile": "qlim", "solution": solution}
        with tempfile.TemporaryDirectory() as tmp, running_server(Path(tmp)/"s.db") as port:
            route = "/api/regulation-audit"
            def post(item):
                status, response, _ = request(port, "POST", route, item)
                return status, response
            code, report = post(payload)
            self.assertEqual((code, report["decision"], report["pv_checked"]), (200, "accepted", 1))
            self.assertEqual(len(report["request_sha256"]), 64)
            case["gen"][1][3] = 52.5
            case["gen"][1][5] = 1.0
            code, report = post(payload)
            self.assertEqual((code, report["decision"], report["pv_violations"]), (200, "inconsistent", 1))
            self.assertEqual(report["failing_checks"], ["local_pv_control"])
            self.assertEqual(report["witnesses"][0]["bus"], 70)
            self.assertAlmostEqual(report["witnesses"][0]["control_distance_linf_pu"], .05)
            self.assertNotIn("pv_checks", report)
            limited = post({**payload, "witness_limit": 0})[1]
            self.assertEqual((limited["witnesses"], limited["witnesses_omitted"]), ([], 1))
            code, report = post({**payload, "solution": {**solution, "bus_ids": [10, 10]}})
            self.assertEqual((code, report["decision"]), (422, "indeterminate"))
            case["gen"][1][3:5] = ["+inf", "-inf"]
            code, report = post(payload)
            self.assertEqual((code, report["decision"]), (200, "inconsistent"))
            self.assertEqual(report["witnesses"][0]["rule"], "above_target_without_qmin")
            self.assertEqual(report["witnesses"][0]["qmin_mvar"], "-inf")
            self.assertEqual(report["witnesses"][0]["qmax_mvar"], "+inf")
            case["gen"][1][5] = 1.05
            self.assertEqual(post(payload)[1]["decision"], "accepted")
            case["gen"][1][3] = None
            self.assertEqual(post(payload)[0], 422)
            self.assertEqual(post({**payload, "witness_limit": 101})[0], 400)
            self.assertEqual(post({**payload, "tolerance": 0})[0], 400)
            self.assertEqual(request(port, "GET", "/api/studies")[1]["studies"], [])

    def test_real_sweep_download_restart_and_static_web(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"studies.sqlite"
            with running_server(db) as port:
                self.assertEqual(request(port, "GET", "/api/health")[1]["status"], "ok")
                if (ROOT/"system/web/index.html").is_file():
                    self.assertEqual(request(port, "GET", "/")[1], (ROOT/"system/web/index.html").read_bytes())
                code, item, headers = request(port, "POST", "/api/studies", PAYLOAD)
                self.assertEqual(code, 202)
                self.assertEqual(headers["Location"], "/api/studies/" + item["id"])
                row = wait_for(port, item["id"], {"succeeded", "error"})
                self.assertEqual(row["status"], "succeeded", row["error"])
                self.assertEqual(row["attempts"], 1)
                self.assertEqual(len(row["result"]["runs"]), 6)
                self.assertTrue(all(r["converged"] and r["audit_passed"] for r in row["result"]["runs"]))
                code, downloaded, headers = request(port, "GET", headers["Location"]+"/download")
                self.assertEqual(code, 200)
                self.assertIn("attachment", headers["Content-Disposition"])
                self.assertEqual(downloaded, row)
            with running_server(db) as port:
                self.assertEqual(request(port, "GET", "/api/studies/"+row["id"])[1], row)
                recent = request(port, "GET", "/api/studies")[1]["studies"]
                self.assertEqual(len(recent), 1)
                self.assertNotIn("case", recent[0])

    def test_intervention_completed_and_exported_with_baseline(self):
        with tempfile.TemporaryDirectory() as tmp, running_server(Path(tmp)/"s.db") as port:
            change = {"bus": 2, "shunt_mvar": 5.0}
            payload = {**PAYLOAD, "request": {**PAYLOAD["request"], "intervention": change}}
            code, job, _ = request(port, "POST", "/api/studies", payload)
            self.assertEqual(code, 202)
            row = wait_for(port, job["id"], {"succeeded","error"})
            self.assertEqual(row["status"], "succeeded", row["error"])
            self.assertEqual(row["request"]["intervention"], change)
            self.assertEqual(len(row["result"]["intervention"]["runs"]), 6)
            self.assertEqual(len(row["result"]["intervention"]["comparison"]), 6)
            self.assertEqual(request(port, "GET", "/api/studies/"+job["id"]+"/download")[1], row)

    def test_crash_recovers_running_and_queued_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"studies.sqlite"
            with running_server(db, blocked=True, max_pending=2) as port:
                code, first, _ = request(port, "POST", "/api/studies", PAYLOAD)
                self.assertEqual(code, 202)
                wait_for(port, first["id"], {"running"})
                code, second, _ = request(port, "POST", "/api/studies", PAYLOAD)
                self.assertEqual(code, 202)
                self.assertEqual(request(port, "GET", "/api/studies/"+first["id"]+"/download")[0], 409)
                self.assertEqual(request(port, "POST", "/api/studies", PAYLOAD)[0], 429)
                competing = subprocess.run(
                    [sys.executable, "system/server.py", "--port", "0", "--database", str(db)],
                    cwd=ROOT, capture_output=True, text=True, timeout=5)
                self.assertNotEqual(competing.returncode, 0)
                self.assertIn("owns this study database", competing.stderr)
            with running_server(db) as port:
                for job, attempts in ((first, 2), (second, 1)):
                    row = wait_for(port, job["id"], {"succeeded", "error"})
                    self.assertEqual(row["status"], "succeeded", row["error"])
                    self.assertEqual(row["attempts"], attempts)

    def test_rejects_invalid_input_and_foreign_origin(self):
        with tempfile.TemporaryDirectory() as tmp, running_server(Path(tmp)/"s.db") as port:
            self.assertEqual(request(port, "POST", "/api/studies", PAYLOAD,
                                     {"Origin": "https://unrelated.invalid"})[0], 403)
            self.assertEqual(request(port, "GET", "/api/health", headers={"Host": "remote.invalid"})[0], 403)
            self.assertEqual(request(port, "POST", "/api/studies", b"{}",
                                     {"Content-Type": "text/plain"})[0], 415)
            self.assertEqual(request(port, "POST", "/api/studies", {})[0], 400)
            self.assertEqual(request(port, "POST", "/api/studies", {**PAYLOAD,
                             "request": {"loads": [1.0]*33, "profiles": ["basic"]}})[0], 400)
            self.assertEqual(request(port, "GET", "/%2E%2E/server.py")[0], 404)
            self.assertEqual(request(port, "GET", "/api/studies/"+("a"*32))[0], 404)
            self.assertEqual(request(port, "GET", "/api/studies")[1]["studies"], [])

    def test_engine_error_is_stored_and_next_study_completes(self):
        with tempfile.TemporaryDirectory() as tmp, running_server(Path(tmp)/"s.db") as port:
            invalid = {**PAYLOAD, "case": {**CASE, "bus": [[1]]}}
            code, item, _ = request(port, "POST", "/api/studies", invalid)
            self.assertEqual(code, 202)
            row = wait_for(port, item["id"], {"succeeded", "error"})
            self.assertEqual(row["status"], "error")
            self.assertTrue(row["error"])
            code, good, _ = request(port, "POST", "/api/studies", PAYLOAD)
            self.assertEqual(code, 202)
            self.assertEqual(wait_for(port, good["id"], {"succeeded","error"})["status"], "succeeded")


if __name__ == "__main__":
    unittest.main()
