"""Localize the observed RTS24 disagreement and run crossed native converter controls."""
import argparse
import json
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np
from pypower.makeYbus import makeYbus

from measure import digest, encoded, from_ppc, metadata, pp, project
from native_adapter import prepare


def terminals(case, solution):
    bus = np.array(case["bus"], dtype=float)
    branch = np.array(case["branch"], dtype=float)
    by_bus = {int(i): n for n, i in enumerate(bus[:, 0])}
    f = np.array([by_bus[int(n)] for n in branch[:, 0]])
    t = np.array([by_bus[int(n)] for n in branch[:, 1]])
    branch[:, 0], branch[:, 1] = f, t
    bus[:, 0] = np.arange(len(bus))
    if list(by_bus) != solution["bus_ids"]:
        raise ValueError("Physical voltage order differs from the source row order")
    volts = np.asarray(solution["vm_pu"]) * np.exp(1j * np.deg2rad(solution["va_deg"]))
    _, yf, yt = makeYbus(case["baseMVA"], bus, branch)
    return np.column_stack([volts[f] * (yf @ volts).conj(), volts[t] * (yt @ volts).conj()]) * case["baseMVA"]


def vector_cmp(a, b):
    diff = np.abs(np.column_stack(((a - b).real, (a - b).imag)))
    return np.max(diff, axis=1)


def pq_pairs(row):
    return [[float(p.real), float(p.imag)] for p in row]


def diagnostics(case, state):
    solution = state["solution"]
    raw = np.column_stack([np.array(solution[k]) @ np.array([1, 1j])
                           for k in ("branch_from_mva", "branch_to_mva")])
    expected = terminals(case, solution)
    changed, trace = prepare(case, aggregate_pv=False)
    equivalent = terminals(changed, solution)
    opposite = {**case, "branch": [r.copy() for r in case["branch"]]}
    rows = np.array(trace["reoriented_branches_1based"]) - 1
    for i in rows:
        r = opposite["branch"][i]
        r[0], r[1] = r[1], r[0]
    other = terminals(opposite, solution)
    equivalent[rows] = equivalent[rows, ::-1]
    other[rows] = other[rows, ::-1]
    if np.max(vector_cmp(equivalent, expected)) / case["baseMVA"] > 1e-10:
        raise ValueError("The normalized transformer failed independent current equivalence")
    er = vector_cmp(raw, expected) / case["baseMVA"]
    ea = vector_cmp(raw, other) / case["baseMVA"]
    return {"profile": state["profile"], "full_port_equivalence_max_pu":
            float(np.max(vector_cmp(equivalent, expected)) / case["baseMVA"]),
            "source_exceedances_1based": (np.flatnonzero(er > 1e-6) + 1).tolist(),
            "source_max_pu": float(er.max()), "opposite_end_max_pu": float(ea.max()),
            "details": [{"source_row_1based": i + 1, "from": int(br[0]), "to": int(br[1]),
                         "tap": br[8], "native_mva": pq_pairs(raw[i]), "source_mva": pq_pairs(expected[i]),
                         "opposite_end_mva": pq_pairs(other[i]), "source_error_pu": float(er[i]),
                         "opposite_end_error_pu": float(ea[i])} for i, br in enumerate(case["branch"])]}


def http_assess(case, solution, profile, url):
    body = encoded({"case": case, "solution": solution, "profile": profile, "tolerance": 1e-6})
    try:
        response = urlopen(Request(url + "/api/regulation-audit", body, {"Content-Type": "application/json"}),
                           timeout=30)
    except HTTPError as exc:
        response = exc
    with response:
        report = json.load(response)
        if report.get("request_sha256") != digest(body):
            raise ValueError("Audit did not acknowledge the exact submitted request")
        return {"http": response.status, "report": report}


def intervention(case, profile, fix_taps, aggregate, url):
    changed, provenance = prepare(case, fix_taps=fix_taps, aggregate_pv=aggregate)
    native = {**changed, **{k: np.array(changed[k], dtype=float) for k in ("bus", "branch", "gen")}}
    net = from_ppc(native, f_hz=60, validate_conversion=False)
    pp.runpp(net, algorithm="nr", calculate_voltage_angles=True, init="flat", numba=False, lightsim2grid=False,
             enforce_q_lims=profile == "qlim", trafo_model="pi", max_iteration=50, tolerance_mva=1e-9)
    if not net.converged:
        raise ValueError("Native solver reported nonconvergence")
    projection_case = {**case, "gen": changed["gen"]}
    sol, mapping = project(projection_case, net)
    reply = http_assess(case, sol, profile, url)
    return {"controls": {"tap": fix_taps, "aggregate_pv": aggregate}, "profile": profile,
            "provenance": provenance, "mappings": mapping, "solution": sol, **reply}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("receipt_zip", type=Path)
    p.add_argument("release")
    p.add_argument("out", type=Path)
    p.add_argument("--url", default="http://127.0.0.1:8765")
    args = p.parse_args()
    if metadata.version("pandapower") != args.release:
        raise ValueError("Wrong installed upstream release")
    with zipfile.ZipFile(args.receipt_zip) as source:
        observed = json.loads(source.read(args.release + ".json"))
    case = observed["cases"]["case24_ieee_rts"]
    localized, replay, controls = [], [], []
    for state in observed["states"]:
        report = state["report"]
        old = report["decision"]
        response = http_assess(observed["cases"][state["network"]], state["solution"], state["profile"], args.url)
        current = response["report"]
        if current["request_sha256"] != state["request_sha256"]:
            raise ValueError("Service replay changed the original submitted bytes")
        replay.append({"network": state["network"], "profile": state["profile"], "before": old, **response})
        if state["network"] == "case24_ieee_rts":
            result = diagnostics(case, state)
            localized.append(result)
            print("NATIVE_LOCAL " + json.dumps({k: v for k, v in result.items() if k != "details"}))
    for profile in ("basic", "qlim"):
        for tap, agg in ((True, False), (False, True), (True, True)):
            try:
                row = intervention(case, profile, tap, agg, args.url)
            except Exception as exc:
                row = {"profile": profile, "controls": {"tap": tap, "aggregate_pv": agg},
                       "error": f"{type(exc).__name__}: {exc}"}
            controls.append(row)
            report = row.get("report", {})
            print("NATIVE_CONTROL " + json.dumps({"release": args.release, "profile": profile, "tap": tap,
                   "aggregate_pv": agg, "error": row.get("error"), "decision": report.get("decision"),
                   "axes": report.get("max_residuals"), "failing": report.get("failing_checks"),
                   "witness_buses": [b["bus"] for b in report.get("witnesses", [])]}))
    matched = sum(r["before"] == r["report"]["decision"] for r in replay)
    print("NATIVE_REPLAY " + json.dumps({"release": args.release, "unchanged": matched, "total": len(replay)}))
    args.out.write_bytes(encoded({"release": args.release, "replay": replay, "localization": localized,
                                 "controls": controls}) + b"\n")
    if any("error" in row for row in controls):
        raise SystemExit("Native intervention execution incomplete")


if __name__ == "__main__":
    main()
