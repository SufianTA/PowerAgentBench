"""Send analytically manufactured point solutions to an unmodified auditor over HTTP."""

import argparse
import hashlib
import json
import math
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent


def bus(number, kind, demand=0, angle=0):
    return [number, kind, 0, demand, 0, 0, 1, 1, angle, 138, 1, 1.1, 0.9]


def unit(number, q, high=1000, low=-1000, target=1, online=1):
    return [number, 0, q, high, low, target, 128, online, 1000, -1000] + [0] * 11


def line(start, end, reactance, online=1):
    return [start, end, 0, reactance, 0, 0, 0, 0, 0, 0, online, -360, 360]


def fixture(name):
    q = 4
    lo, hi = 4, 18
    voltage = 1 + 1 / 64
    tol = 1e-6
    base, x = 128, 0.25
    if name in ("upper_at_low_voltage", "zero_width_below", "unlimited_upper_no_max_mode"):
        voltage = 1 - 1 / 64
    if name in ("upper_at_low_voltage", "wrong_side_balanced"):
        q = 18
    if name.startswith("zero_width"):
        q = lo = hi = 8
    if name.startswith("unlimited_upper"):
        hi = "+inf"
    if name == "unlimited_lower_no_min_mode":
        lo = "-inf"
    if name in ("unlimited_lower_no_min_mode", "unlimited_upper_no_max_mode"):
        q = 12
    if name == "all_unbounded_target":
        voltage, q, lo, hi = 1, 8, "-inf", "+inf"
    if name.startswith("tolerance_"):
        tol = 2 ** -18
        q = 4 + base * tol
        if name == "tolerance_one_step_outside":
            q += base * 2 ** -20
    if name.startswith("same_mvar"):
        base, x = (100, 0.25) if name == "same_mvar_100" else (200, 0.5)
        q = 4.00015
        if name.endswith("adjusted_tol"):
            tol = 0.5e-6
    q_from = base * (1 - voltage) / x
    q_to = base * voltage * (voltage - 1) / x
    case = {
        "version": "2", "baseMVA": base,
        "bus": [bus(101, 3), bus(211, 2, q - q_to)],
        "gen": [unit(101, q_from), unit(211, q, hi, lo)],
        "branch": [line(101, 211, x)],
    }
    # Deliberately use a different result-bus order than source-bus order.
    s = {
        "converged": True, "bus_ids": [211, 101], "vm_pu": [voltage, 1],
        "va_deg": [0, 0], "generation_by_bus_mva": [[0, q], [0, q_from]],
        "branch_from_mva": [[0, q_from]], "branch_to_mva": [[0, q_to]],
    }
    def append_result(number, vm, va, pg=0, qg=0):
        for key, value in (("bus_ids", number), ("vm_pu", vm), ("va_deg", va),
                           ("generation_by_bus_mva", [pg, qg])):
            s[key].append(value)

    if name in ("offline_unit_ignored", "online_incompatible_targets"):
        case["gen"].append(unit(211, 0, 600, -600, 1.04, int(name.startswith("online"))))
    if name.startswith("island") or name in ("closed_tie_two_refs", "pq_bus_phantom_output"):
        ref_type = 1 if name == "islands_missing_ref" else 3
        case["bus"].extend([bus(703, ref_type, angle=37), bus(709, 1, angle=37)])
        case["gen"].append(unit(703, 0))
        case["branch"].extend([line(703, 709, x), line(101, 703, x, int(name == "closed_tie_two_refs"))])
        angle = 37 + {"island_reference_shift": 4, "island_reference_wrap": 360}.get(name, 0)
        append_result(703, 1, angle)
        p, qg = (7, -3) if name == "pq_bus_phantom_output" else (0, 0)
        append_result(709, 1, angle, p, qg)
        for key in ("branch_from_mva", "branch_to_mva"):
            s[key].extend([[0, 0], [0, 0]])
    if name.startswith("offline_bus"):
        case["bus"].append(bus(901, 4))
        p, qg = (7, -3) if name == "offline_bus_phantom_output" else (0, 0)
        append_result(901, None, 0 if name == "offline_bus_half_null" else None, p, qg)
    if name == "nonboolean_converged":
        s["converged"] = "false"
    if name == "reversed_bounds":
        case["gen"][1][3:5] = [4, 18]
    return {"case": case, "solution": s, "profile": "qlim", "tolerance": tol}


def request(url, payload):
    raw = json.dumps(payload, allow_nan=False, separators=(",", ":")).encode()
    req = Request(url + "/api/regulation-audit", raw, {"Content-Type": "application/json"})
    for attempt in range(50):
        try:
            response = urlopen(req, timeout=10)
        except HTTPError as error:
            response = error
        except URLError:
            if attempt == 49:
                raise
            time.sleep(0.2)
            continue
        with response:
            return response.status, json.load(response), hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:18765")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    predictions = json.loads((ROOT / "predictions.json").read_text(encoding="utf-8"))
    rows = []
    for expect in predictions["rows"]:
        name, goal, target = expect["id"], expect["decision"], expect["distance_pu"]
        payload = fixture(name)
        status, report, digest = request(args.url, payload)
        want_status = 422 if goal == "indeterminate" else 200
        observed = report.get("decision")
        witnesses = report.get("witnesses", [])
        metrics = report.get("max_residuals") or {}
        max_distance = metrics.get("control_distance_linf_pu")
        if max_distance is None and witnesses:
            max_distance = max(w["control_distance_linf_pu"] for w in witnesses)
        # An API may omit sub-tolerance witnesses; never infer a zero-valued distance.
        problems = []
        if observed != goal or status != want_status:
            problems.append("decision_or_status")
        if target is not None and max_distance is not None:
            if not math.isclose(target, max_distance, rel_tol=1e-8, abs_tol=1e-12):
                problems.append("graph_distance")
        if goal == "inconsistent" and target is not None:
            if not any(w.get("bus_id") == 211 for w in witnesses):
                problems.append("missing_bus_211")
        row = {"id": name, "expected": goal, "observed": observed, "status": status,
               "expected_distance_pu": target, "reported_distance_pu": max_distance,
               "issues": problems, "payload_sha256": digest}
        print("EDGE_ROW", json.dumps(row, separators=(",", ":")), flush=True)
        rows.append(dict(row, response=report, payload=payload))
    summary = {"total": len(rows), "agreement": sum(not r["issues"] for r in rows),
               "differences": [r["id"] for r in rows if r["issues"]]}
    print("EDGE_SUMMARY", json.dumps(summary), flush=True)
    args.out.write_text(json.dumps({"product_revision": args.revision, "summary": summary,
                                   "rows": rows}, allow_nan=False, indent=2), encoding="utf-8")
    return int(summary["agreement"] != summary["total"])


if __name__ == "__main__":
    raise SystemExit(main())
