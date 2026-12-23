"""AC adapter revision trial. This client uses only Python's standard library."""

import argparse
import cmath
import contextlib
import hashlib
import json
import math
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


HERE = Path(__file__).resolve().parent
BUS_IDS = [407, 901, 32, 8888]
BASE = 137.5
TOL = 1e-6
BASELINE = "2dc6b39608b7f18c47fadf83f1f0fa6696f9c941"
MANIFEST = "ff98af87a17dfc7591f3d371beb77bd5ff61a126"


def pair(z):
    return [z.real, z.imag]


def circuit(row, v):
    """Evaluate an ideal complex tap and a series impedance between two shunts."""
    f, t, r, x, b, _, _, _, ratio, shift, status = row[:11]
    if not status:
        return 0j, 0j
    tap = cmath.rect(ratio or 1, math.radians(shift))
    vf, vt = v[f], v[t]
    internal = vf / tap
    series = (internal - vt) / complex(r, x)
    i_at_f = (series + 0.5j * b * internal) / tap.conjugate()
    i_at_t = -series + 0.5j * b * vt
    sf = BASE * vf * i_at_f.conjugate()
    st = BASE * vt * i_at_t.conjugate()
    # Circuit conservation, including complex series loss and both charging shunts.
    loss = BASE * (complex(r, x) * abs(series) ** 2 -
                   0.5j * b * (abs(internal) ** 2 + abs(vt) ** 2))
    assert abs(sf + st - loss) < 1e-10
    return sf, st


def branch(f, t, r, x, b, tap=0, shift=0, status=1):
    return [f, t, r, x, b, 0, 0, 0, tap, shift, status, -360, 360]


def nominal():
    vm, va = [1.03, 1.01, .976, None], [15, 8, 2, None]
    v = {bus: cmath.rect(m, math.radians(a)) for bus, m, a in
         zip(BUS_IDS, vm, va) if m is not None}
    branches = [branch(407, 901, .012, .12, .032),
                branch(407, 901, .022, .18, .045, 1.05, 8),
                branch(901, 32, .016, .14, .023),
                branch(407, 8888, .02, .21, .01, status=0)]
    terminals = [circuit(br, v) for br in branches]
    injections = dict.fromkeys(BUS_IDS, 0j)
    for br, (sf, st) in zip(branches, terminals):
        injections[br[0]] += sf
        injections[br[1]] += st
    # Nameplate shunts in MW and MVAr at nominal voltage, +BS is capacitive.
    gs, bs = [.7, .3, 1.2, 0], [1.3, -3.75, 2.1, 0]
    need = [injections[k] + complex(g, -b) * (m or 0)**2
            for k, g, b, m in zip(BUS_IDS, gs, bs, vm)]
    loads = [complex(12, 4), complex(80, 29), -need[2], 0j]
    generation = [x + d for x, d in zip(need, loads)]
    assert generation[2:] == [0j, 0j] and loads[2].real > 0
    buses = [[k, kind, *pair(d), g, b, 1, m or 1, a or 0, kv, 1, 1.15, .85]
             for k, kind, d, g, b, m, a, kv in zip(
                 BUS_IDS, [3, 2, 1, 4], loads, gs, bs, vm, va, [230, 115, 115, 115])]
    gens = []
    for k, s, width, target, online in [
        (407, generation[0], 500, vm[0], 1), (901, .4 * generation[1], 35, vm[1], 1),
        (901, .6 * generation[1], 45, vm[1], 1), (901, 0j, 900, 1.08, 0)]:
        gens.append([k, *pair(s), s.imag + width, s.imag - width, target,
                     BASE, online, 600, -600] + [0] * 11)
    data = {"version": "2", "baseMVA": BASE, "bus": buses, "gen": gens, "branch": branches}
    state = {"converged": True, "bus_ids": BUS_IDS.copy(), "vm_pu": vm, "va_deg": va,
             "generation_by_bus_mva": list(map(pair, generation)),
             "branch_from_mva": [pair(s) for s, _ in terminals],
             "branch_to_mva": [pair(s) for _, s in terminals]}
    return {"case": data, "solution": state, "profile": "qlim", "tolerance": TOL}


def revision(key):
    req = nominal()
    s, c = req["solution"], req["case"]
    units = c["gen"][1:3]
    bus_keys = ("bus_ids", "vm_pu", "va_deg", "generation_by_bus_mva")
    if key == "A01":
        pass
    elif key == "A02":
        for name in bus_keys:
            s[name] = [s[name][i] for i in [2, 3, 0, 1]]
    elif key == "A03":
        for i, offset in enumerate([360, -360, 360]):
            s["va_deg"][i] += offset
    elif key == "A04":
        c["baseMVA"] *= 2
        for br in c["branch"]:
            br[2] *= 2
            br[3] *= 2
            br[4] /= 2
    elif key in ("A05", "A06"):
        for unit in units:
            unit[3] = unit[2]
            unit[5] += .012 if key == "A05" else -.012
    elif key in ("A07", "A08"):
        if key == "A07":
            req["profile"] = "basic"
        for unit in units:
            unit[3] = unit[2] - 6.875
    elif key == "A09":
        units[0][3] = "+inf"
        for unit in units:
            unit[5] += .012
    elif key == "A10":
        units[1][5] += .02
    elif key == "A11":
        for name in bus_keys:
            del s[name][2]
    elif key == "A12":
        s["bus_ids"][2] = 901
    elif key == "A13":
        for name in ("branch_from_mva", "branch_to_mva"):
            s[name][0], s[name][1] = s[name][1], s[name][0]
    elif key == "A14":
        s["branch_to_mva"][2][1] *= -1
    elif key == "A15":
        s["branch_from_mva"][3][0] = 1.375
    elif key == "A16":
        c["branch"][1][9] = 0
    elif key == "A17":
        s["generation_by_bus_mva"][2][1] = 13.75
    elif key == "A18":
        for i in range(3):
            s["va_deg"][i] += 7
    elif key in ("A19", "A20"):
        delta = .5 if key == "A19" else 2
        s["branch_to_mva"][0][1] += delta * TOL * BASE
    else:
        raise ValueError(key)
    return req


def exchange(url, req):
    body = json.dumps(req, separators=(",", ":"), allow_nan=False).encode()
    digest = hashlib.sha256(body).hexdigest()
    request = Request(url + "/api/regulation-audit", data=body,
                      headers={"Content-Type": "application/json"})
    try:
        response = urlopen(request, timeout=30)
    except HTTPError as exc:
        response = exc
    with response:
        return response.status, json.load(response), digest


def uses_value(report, predicate):
    if isinstance(report, dict):
        return any(uses_value(x, predicate) for x in report.values())
    if isinstance(report, list):
        return any(uses_value(x, predicate) for x in report)
    return predicate(report)


def run(url, path, revision_sha):
    plan = json.loads((HERE / "manifest.json").read_text())
    rows = []
    for spec in plan["cases"]:
        key, expected = spec["id"], spec["expected"]
        status, report, digest = exchange(url, revision(key))
        seen = report.get("decision")
        digest_ok = uses_value(report, lambda value: value == digest)
        witness_ok = key not in ("A06", "A08", "A09") or any(
            any(w.get(field) == 901 for field in ("bus", "bus_id", "bus_number"))
            for w in report.get("witnesses", []) if isinstance(w, dict))
        passed = (seen == expected and status == (422 if expected == "indeterminate" else 200)
                  and digest_ok and witness_ok)
        rows.append({"id": key, "name": spec["revision"], "expected": expected,
                     "http_status": status, "decision": seen, "request_sha256": digest,
                     "digest_match": digest_ok, "witness_match": witness_ok,
                     "passed": passed, "response": report})
        print(key, expected, status, seen, "PASS" if passed else "FAIL", flush=True)
    record = {"schema": 1, "product_commit": revision_sha, "manifest_commit": MANIFEST,
              "nominal_request": nominal(), "trials": rows,
              "matches": sum(row["passed"] for row in rows), "total": len(rows)}
    path.write_text(json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n")
    return record["matches"] == record["total"]


@contextlib.contextmanager
def local_server(server_dir):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryDirectory() as tmp:
        p = subprocess.Popen([sys.executable, "system/server.py", "--database",
                              str(Path(tmp) / "studies.sqlite3"), "--port", str(port)],
                             cwd=server_dir)
        try:
            deadline = time.monotonic() + 40
            while p.poll() is None and time.monotonic() < deadline:
                try:
                    with urlopen(url + "/api/health", timeout=2) as response:
                        if response.status == 200:
                            break
                except (URLError, TimeoutError):
                    time.sleep(.1)
            else:
                raise RuntimeError("Study service failed to start")
            yield url
        finally:
            p.terminate()
            p.wait(timeout=10)


if __name__ == "__main__":
    a = argparse.ArgumentParser(__doc__)
    source = a.add_mutually_exclusive_group(required=True)
    source.add_argument("--url", help="URL of the existing study server")
    source.add_argument("--server-dir", type=Path, help="gridwork-acpf directory to serve")
    a.add_argument("--product-sha", default="user-selected server")
    a.add_argument("--out", type=Path, required=True)
    args = a.parse_args()
    service = contextlib.nullcontext(args.url) if args.url else local_server(args.server_dir)
    with service as endpoint:
        sys.exit(0 if run(endpoint, args.out, args.product_sha) else 1)
