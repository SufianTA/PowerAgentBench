"""Compare CLI, scalar evaluator and durable study rows on a two-bus DC declaration."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "challenge"))
from challenge import local_server


def request(url, body=None):
    if body is None:
        req = url
    else:
        req = Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=10) as response:
        return response.status, json.load(response)


def durable(url, case):
    status, job = request(url + "/api/studies", {"case": case, "request": {
        "loads": [1], "profiles": ["basic", "qlim"], "intervention": {"bus": 2, "shunt_mvar": 1}}})
    assert status == 202
    item_url = url + "/api/studies/" + job["id"]
    for _ in range(100):
        _, record = request(item_url)
        if record["status"] in ("error", "succeeded"):
            break
        time.sleep(.05)
    assert record["status"] == "succeeded" and record["case"] == case, record
    _, downloaded = request(item_url + "/download")
    assert downloaded == record
    result = record["result"]
    rows = result["runs"] + result["intervention"]["runs"]
    return {"post_http": status, "job_status": record["status"], "download_equals_record": True,
            "case_sha256": result["case_sha256"], "rows": [
                {k: r[k] for k in ("profile", "status", "converged", "solver_status", "audit_passed", "error")}
                for r in rows], "comparison": result["intervention"]["comparison"]}


def run(product, sha):
    sys.path.insert(0, str(product))
    from audit import evaluate
    from solver import solve
    from numpy import array
    base = json.loads((product / "two_bus.json").read_text())
    nominal = solve(base)
    assert nominal["converged"]
    # Standard MATPOWER columns F_BUS through LOSS1, nominal five-MW transfer.
    on = [1, 2, 1, 5, 5, 0, 0, 1, 1, 0, 10, -10, 10, -10, 10, 0, 0]
    off = on.copy()
    off[2] = 0
    bad = on.copy()
    bad[2] = 2
    rows = []
    with local_server(product) as url:
        for name, extra in [("absent", {}), ("empty", {"dcline": []}),
                            ("offline", {"dcline": [off]}), ("active", {"dcline": [on]}),
                            ("invalid_status", {"dcline": [bad]}),
                            ("short", {"dcline": [[1, 2, 0]]})]:
            case = {**base, **extra}
            body = json.dumps(case, separators=(",", ":")).encode()
            cli = subprocess.run([sys.executable, "run.py", "-", "--profile", "qlim"], cwd=product,
                                 input=body, capture_output=True, timeout=20)
            out = json.loads(cli.stdout)
            assert out["input_sha256"] == hashlib.sha256(body).hexdigest()
            try:
                scalar = {"passed": bool(evaluate(case, nominal)["passed"])}
            except ValueError as exc:
                scalar = {"passed": False, "error": str(exc)}
            native = {**case}
            for field in ["bus", "gen", "branch", "dcline"]:
                if field in native:
                    native[field] = array(native[field], dtype=float)
            numpy_state = solve(native)
            rows.append({"case": name, "input_sha256": out["input_sha256"], "solver": {
                "cli_exit": cli.returncode, "converged": out["solution"]["converged"],
                "status": out["solution"]["status"], "error": out["solution"].get("message"),
                "audit_passed": out["audit"]["passed"] if out["audit"] is not None else None},
                "numpy_caller": {"converged": numpy_state["converged"], "status": numpy_state["status"],
                                 "error": numpy_state.get("message")},
                "scalar": scalar, "study": durable(url, case)})
    return {"product_commit": sha, "rows": rows}


def grade(report):
    failures = []
    for row in report["rows"]:
        good = row["case"] in ("absent", "empty", "offline")
        cli, native, scalar, study = (row[f] for f in ("solver", "numpy_caller", "scalar", "study"))
        ok = cli["cli_exit"] == (0 if good else 2) and cli["converged"] == good
        ok &= native["converged"] == good and scalar["passed"] == good
        if not good:
            ok &= cli["status"] == native["status"] == "invalid_case"
            ok &= "dcline" in (cli["error"] or "") and "dcline" in scalar.get("error", "")
        ok &= all(r["status"] == ("verified" if good else "input_error") and r["converged"] == good
                  and r["audit_passed"] == (True if good else None) for r in study["rows"])
        ok &= all(item["comparable"] == good for item in study["comparison"])
        if not ok:
            failures.append(row["case"])
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--product", required=True, type=Path)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--observe", action="store_true", help="Record a historical baseline")
    args = parser.parse_args()
    report = run(args.product.resolve(), args.sha)
    report["failed_expected_behaviors"] = grade(report)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print("ENTRYPOINT_SUMMARY", [(r["case"], r["solver"]["status"], r["scalar"]["passed"],
                                 [s["status"] for s in r["study"]["rows"]]) for r in report["rows"]])
    sys.exit(0 if args.observe or not report["failed_expected_behaviors"] else 2)
