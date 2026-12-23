"""Local HTTP API for persistent PowerGrid studies. Run python system/server.py."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import sqlite3
import sys
import threading
from urllib.parse import unquote, urlsplit
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from regulation_audit.check import audit_state, finite
from system.study import normalize_request, run_study

MAX_BODY = 16 * 1024 * 1024
MAX_ROWS = {"bus": 20_000, "branch": 50_000, "gen": 20_000}
STUDY_PATH = re.compile(r"/api/studies/([0-9a-f]{32})(/download)?")
PUBLIC_FIELDS = "id,name,status,created_at,updated_at,attempts,error"


def now():
    return datetime.now(timezone.utc).isoformat()


def encode(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False)


class QueueFull(Exception):
    pass


def validate_case(case):
    if not isinstance(case, dict) or "baseMVA" not in case:
        raise ValueError("case must contain baseMVA and MATPOWER bus, gen and branch matrices")
    for field, max_rows in MAX_ROWS.items():
        matrix = case.get(field)
        if not isinstance(matrix, list) or len(matrix) > max_rows:
            raise ValueError(f"{field} must be a matrix with at most {max_rows} rows")
    if not case["bus"]:
        raise ValueError("case must contain at least one bus")


def validate_job(payload):
    if not isinstance(payload, dict) or set(payload) - {"name", "case", "request"}:
        raise ValueError("expected an object with case, request and optional name")
    case = payload.get("case")
    validate_case(case)
    request = normalize_request(payload.get("request"))
    name = payload.get("name", "Untitled study")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 120:
        raise ValueError("name must contain 1 to 120 characters")
    # Strict JSON also rejects a floating overflow such as 1e999.
    return name.strip(), encode(case), encode(request)


def regulation_audit(payload):
    allowed = {"case", "solution", "profile", "tolerance", "witness_limit"}
    if not isinstance(payload, dict) or set(payload) - allowed:
        raise ValueError("expected case, solution, profile and optional tolerance and witness_limit")
    case = payload.get("case")
    validate_case(case)
    solution = payload.get("solution")
    if not isinstance(solution, dict) or "solution" in solution:
        raise ValueError("solution must be a raw candidate state, unwrap any solver receipt first")
    profile = payload.get("profile")
    if profile not in ("basic", "qlim"):
        raise ValueError("explicit basic or qlim profile required")
    tolerance = finite(payload.get("tolerance", 1e-6))
    if tolerance <= 0:
        raise ValueError("tolerance must be positive")
    limit = payload.get("witness_limit", 20)
    if type(limit) is not int or not 0 <= limit <= 100:
        raise ValueError("witness_limit must be an integer from 0 to 100")
    report = audit_state(case, solution, profile, tolerance)
    report.pop("pv_checks", None)
    witnesses = report.get("witnesses", [])
    for witness in witnesses[:limit]:
        rows = witness["source_generator_rows_1based"]
        witness["online_generator_count"] = len(rows)
        witness["source_generator_rows_1based"] = rows[:20]
    report["witnesses"] = witnesses[:limit]
    report["witnesses_omitted"] = max(0, len(witnesses) - limit)
    if "reason" in report:
        report["reason"] = report["reason"][:500]
    return report


def acquire_store(path):
    """Hold one OS lock per store. The OS releases it on process death."""
    stream = open(str(path) + ".lock", "a+b")
    try:
        if os.name == "nt":
            import msvcrt
            if os.fstat(stream.fileno()).st_size == 0:
                stream.write(b"0")
                stream.flush()
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        stream.close()
        raise RuntimeError("another server owns this study database or it is inaccessible") from exc
    return stream


class StudyStore:
    def __init__(self, database, max_pending=16, runner=run_study):
        if max_pending < 1:
            raise ValueError("max_pending must be positive")
        self.path = Path(database).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = acquire_store(self.path)
        self.max_pending = max_pending
        self.runner = runner
        self.wake = threading.Event()
        self.stop = threading.Event()
        try:
            with self.db() as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("""CREATE TABLE IF NOT EXISTS studies (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                    case_json TEXT NOT NULL, request_json TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0, result_json TEXT, error TEXT
                )""")
                db.execute("CREATE INDEX IF NOT EXISTS studies_queue ON studies(status,created_at)")
                # A live second server cannot hold this store's OS lock.
                db.execute("UPDATE studies SET status='queued',updated_at=? WHERE status='running'", (now(),))
            self.worker = threading.Thread(target=self.work, name="powergrid-study", daemon=True)
            self.worker.start()
        except BaseException:
            self.lock.close()
            raise

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=10.0)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def close(self):
        self.stop.set()
        self.wake.set()
        self.worker.join()
        self.lock.close()

    def submit(self, payload):
        name, case, request = validate_job(payload)
        job_id, created = uuid.uuid4().hex, now()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            pending = db.execute("SELECT count(*) FROM studies WHERE status IN ('queued','running')").fetchone()[0]
            if pending >= self.max_pending:
                raise QueueFull("study queue is full")
            db.execute("""INSERT INTO studies(id,name,status,created_at,updated_at,case_json,request_json)
                          VALUES(?,?,'queued',?,?,?,?)""", (job_id, name, created, created, case, request))
        self.wake.set()
        return {"id": job_id, "name": name, "status": "queued", "created_at": created,
                "updated_at": created, "attempts": 0, "error": None}

    def recent(self):
        with self.db() as db:
            rows = db.execute(f"SELECT {PUBLIC_FIELDS} FROM studies ORDER BY created_at DESC,rowid DESC LIMIT 100")
            return [dict(row) for row in rows]

    def get(self, job_id):
        with self.db() as db:
            r = db.execute("SELECT * FROM studies WHERE id=?", (job_id,)).fetchone()
        if r is None:
            return None
        record = {key: r[key] for key in PUBLIC_FIELDS.split(",")}
        record.update(case=json.loads(r["case_json"]), request=json.loads(r["request_json"]),
                      result=json.loads(r["result_json"]) if r["result_json"] is not None else None)
        return record

    def run_next(self):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            r = db.execute("""SELECT id,case_json,request_json FROM studies
                              WHERE status='queued' ORDER BY created_at,rowid LIMIT 1""").fetchone()
            if r is None:
                return False
            db.execute("UPDATE studies SET status='running',attempts=attempts+1,updated_at=? WHERE id=?",
                       (now(), r["id"]))
        try:
            result = encode(self.runner(json.loads(r["case_json"]), json.loads(r["request_json"])))
            status, error = "succeeded", None
        except Exception as exc:
            status, result, error = "error", None, f"{type(exc).__name__}: {exc}"[:1500]
        with self.db() as db:
            db.execute("UPDATE studies SET status=?,result_json=?,error=?,updated_at=? WHERE id=?",
                       (status, result, error, now(), r["id"]))
        return True

    def work(self):
        while not self.stop.is_set():
            self.wake.clear()
            if not self.run_next():
                self.wake.wait(5)


class StudyHTTP(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, store, web):
        self.store = store
        self.web = Path(web).resolve()
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    server_version = "PowerGrid"
    timeout = 15

    def send_bytes(self, code, data, mime, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def reply(self, code, value, extra=None):
        self.send_bytes(code, encode(value).encode("utf-8"), "application/json; charset=utf-8", extra)

    def local_host(self):
        # Reject DNS-rebinding Host values even for GETs. A Docker port
        # published on loopback still has a localhost Host header.
        try:
            parsed = urlsplit("//" + self.headers.get("Host", ""))
            return (parsed.hostname in {"localhost", "127.0.0.1", "::1"}
                    and not (parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment)
                    and (parsed.port is None or 0 < parsed.port < 65536))
        except ValueError:
            return False

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.local_host():
            return self.reply(403, {"error": "local Host required"})
        path = urlsplit(self.path).path
        store = self.server.store
        if path == "/api/health":
            healthy = store.worker.is_alive()
            return self.reply(200 if healthy else 503,
                              {"status": "ok" if healthy else "worker_unavailable", "max_pending": store.max_pending})
        if path == "/api/studies":
            return self.reply(200, {"studies": store.recent()})
        match = STUDY_PATH.fullmatch(path)
        if match:
            row = store.get(match[1])
            if row is None:
                return self.reply(404, {"error": "unknown study"})
            if match[2] and row["status"] != "succeeded":
                return self.reply(409, {"error": "study has no completed result", "status": row["status"]})
            headers = {"Content-Disposition": f'attachment; filename="powergrid-{match[1]}.json"'} if match[2] else {}
            return self.reply(200, row, headers)
        if path.startswith("/api/"):
            return self.reply(404, {"error": "unknown API route"})
        root = self.server.web
        try:
            local = (root / (unquote(path).lstrip("/") or "index.html")).resolve()
            if not local.is_relative_to(root) or not local.is_file():
                return self.reply(404, {"error": "file not found"})
            data = local.read_bytes()
        except (OSError, ValueError):
            return self.reply(404, {"error": "file not found"})
        mime = mimetypes.guess_type(local.name)[0] or "application/octet-stream"
        if local.suffix == ".js":
            mime = "text/javascript"
        self.send_bytes(200, data, mime)

    def do_POST(self):
        if not self.local_host():
            return self.reply(403, {"error": "local Host required"})
        host = self.headers.get("Host", "").lower()
        origin = self.headers.get("Origin")
        if ((origin is not None and origin.lower() != "http://" + host)
                or self.headers.get("Sec-Fetch-Site", "").lower() == "cross-site"):
            return self.reply(403, {"error": "cross-origin request refused"})
        path = urlsplit(self.path).path
        if path not in ("/api/studies", "/api/regulation-audit"):
            return self.reply(404, {"error": "unknown API route"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "application/json required"})
        if self.headers.get("Transfer-Encoding") is not None:
            return self.reply(400, {"error": "use a Content-Length request"})
        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self.reply(411, {"error": "Content-Length required"})
        if not 0 < size <= MAX_BODY:
            return self.reply(413, {"error": "empty body or request exceeds the 16 MiB limit"})
        try:
            data = self.rfile.read(size)
            if len(data) != size:
                raise ValueError("incomplete request")
            payload = json.loads(data.decode("utf-8"))
            if path == "/api/regulation-audit":
                report = regulation_audit(payload)
                report["request_sha256"] = hashlib.sha256(data).hexdigest()
                return self.reply(422 if report["decision"] == "indeterminate" else 200, report)
            row = self.server.store.submit(payload)
        except (ValueError, TypeError, OverflowError, RecursionError) as exc:
            return self.reply(400, {"error": str(exc)[:500]})
        except QueueFull as exc:
            return self.reply(429, {"error": str(exc)}, {"Retry-After": "5"})
        return self.reply(202, row, {"Location": "/api/studies/" + row["id"]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", choices=["127.0.0.1", "0.0.0.0"],
                        help="bind address; use 0.0.0.0 only inside a loopback-published container")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--database", type=Path,
                        default=Path.home()/".powergrid"/"studies.sqlite3")
    parser.add_argument("--max-pending", type=int, default=16)
    args = parser.parse_args()
    store = StudyStore(args.database, args.max_pending)
    try:
        with StudyHTTP((args.host, args.port), store, Path(__file__).parent/"web") as http:
            print(f"PowerGrid ready at http://127.0.0.1:{http.server_port}", flush=True)
            try:
                http.serve_forever()
            except KeyboardInterrupt:
                pass
    finally:
        store.close()


if __name__ == "__main__":
    main()
