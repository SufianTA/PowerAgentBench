"""Measure native, release-pinned pandapower candidates through a running audit service."""
import argparse
import hashlib
import inspect
import json
import platform
from importlib import metadata
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np
import pandapower as pp
from pandapower.converter.pypower.from_ppc import from_ppc
from pypower.case6ww import case6ww
from pypower.case24_ieee_rts import case24_ieee_rts


def encoded(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def source_case(source):
    return {"version": "2", "baseMVA": float(source["baseMVA"]),
            **{key: np.asarray(source[key]).tolist() for key in ("bus", "branch", "gen")}}


def element_at(net, family, row, used):
    lookup = net._from_ppc_lookups[family]
    kind = str(lookup.at[row, "element_type"])
    native = int(lookup.at[row, "element"])
    key = (kind, native)
    if key in used:
        raise ValueError(f"Duplicate {family} native row {key}")
    used.add(key)
    return kind, native, net[kind].loc[native], net["res_" + kind].loc[native]


def project(case, net):
    labels = [int(row[0]) for row in case["bus"]]
    if len(set(labels)) != len(labels) or set(labels) != set(net.bus.index):
        raise ValueError("Source and native bus identity differ")
    generation = {bus: np.zeros(2) for bus in labels}
    mappings = {"bus": [], "gen": [], "branch": []}
    for row_id, row in enumerate(case["bus"]):
        bus = int(row[0])
        kv = float(net.bus.at[bus, "vn_kv"])
        if kv != float(row[9]) or kv <= 0:
            raise ValueError(f"Invalid bus base at source row {row_id}")
        mappings["bus"].append({"row": row_id, "source_bus": bus, "native_bus": bus, "kv": kv})

    used = set()
    for row_id, row in enumerate(case["gen"]):
        bus = int(row[0])
        kind, idx, element, result = element_at(net, "gen", row_id, used)
        if kind not in {"ext_grid", "gen", "sgen"} or int(element.bus) != bus:
            raise ValueError(f"Generator source/native bus mismatch at row {row_id}")
        online = row[7] > 0
        if bool(element.in_service) != online:
            raise ValueError(f"Generator in-service mismatch at row {row_id}")
        power = [float(result.p_mw), float(result.q_mvar)] if online else [0., 0.]
        generation[bus] += power
        mappings["gen"].append({"row": row_id, "source_bus": bus, "native_bus": int(element.bus),
                                "kind": kind, "native_id": idx, "online": online, "mva": power})

    used.clear()
    power_from, power_to = [], []
    for row_id, row in enumerate(case["branch"]):
        kind, idx, element, result = element_at(net, "branch", row_id, used)
        if kind == "trafo":
            sides = ["hv", "lv"]
        elif kind in {"line", "impedance"}:
            sides = ["from", "to"]
        else:
            raise ValueError(f"Unsupported element {kind}")
        native_buses = [int(element[side + "_bus"]) for side in sides]
        source_buses = [int(row[0]), int(row[1])]
        if native_buses == source_buses:
            aligned = sides
        elif native_buses[::-1] == source_buses:
            aligned = sides[::-1]
        else:
            raise ValueError(f"Branch source/native endpoints differ at row {row_id}")
        if bool(element.in_service) != bool(row[10]):
            raise ValueError(f"Branch in-service mismatch at row {row_id}")
        for target, side in zip((power_from, power_to), aligned):
            target.append([float(result[f"p_{side}_mw"]), float(result[f"q_{side}_mvar"])])
        mappings["branch"].append({"row": row_id, "kind": kind, "native_id": idx,
                                   "source_buses": source_buses, "native_buses": native_buses,
                                   "native_sides": sides, "source_ordered_sides": aligned})
    solution = {"converged": True, "bus_ids": labels, "vm_pu": net.res_bus.loc[labels, "vm_pu"].tolist(),
                "va_deg": net.res_bus.loc[labels, "va_degree"].tolist(),
                "generation_by_bus_mva": [generation[i].tolist() for i in labels],
                "branch_from_mva": power_from, "branch_to_mva": power_to}
    return solution, mappings


def run_one(name, network, profile, url):
    state = {"network": name, "profile": profile, "case_sha256": digest(encoded(network))}
    stage = "convert"
    try:
        ppc = {**network, **{k: np.array(network[k], dtype=float, copy=True) for k in ("bus", "gen", "branch")}}
        net = from_ppc(ppc, f_hz=60, validate_conversion=False)
        stage = "solve"
        pp.runpp(net, algorithm="nr", calculate_voltage_angles=True, init="flat", numba=False,
                 lightsim2grid=False, enforce_q_lims=profile == "qlim", trafo_model="pi",
                 max_iteration=50, tolerance_mva=1e-9)
        state["native_converged"] = bool(net.converged)
        if not net.converged:
            raise ValueError("Native solver reported nonconvergence")
        stage = "project"
        solution, mappings = project(network, net)
        state.update(solution=solution, mappings=mappings)
        body = encoded({"case": network, "solution": solution, "profile": profile, "tolerance": 1e-6})
        stage = "http"
        request = Request(url + "/api/regulation-audit", body, {"Content-Type": "application/json"})
        try:
            response = urlopen(request, timeout=30)
        except HTTPError as exc:
            response = exc
        with response:
            report = json.load(response)
            state.update(http=response.status, report=report, request_sha256=digest(body))
        if report.get("request_sha256") != digest(body) or report.get("decision") not in {
                "accepted", "inconsistent", "indeterminate"}:
            raise ValueError("Response digest or decision failed verification")
        state["status"] = "assessed"
    except Exception as exc:
        state.update(status=stage + "_error", error=f"{type(exc).__name__}: {exc}")
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", choices=["3.5.5", "3.5.6"])
    parser.add_argument("system", type=Path, help="gridwork-acpf directory at the protocol commit")
    parser.add_argument("out", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    args = parser.parse_args()
    versions = {p: metadata.version(p) for p in ("pandapower", "PYPOWER", "pandas", "numpy", "scipy")}
    if versions["pandapower"] != args.release:
        raise ValueError(f"Installed release differs: {versions}")
    fixture = args.system / "conformance/forensics/unity-tap-case.json"
    cases = {"unity-tap": json.loads(fixture.read_bytes()), "case6ww": source_case(case6ww()),
             "case24_ieee_rts": source_case(case24_ieee_rts())}
    states = [run_one(name, case, profile, args.url) for name, case in cases.items() for profile in ("basic", "qlim")]
    result = {"schema": 1, "python": platform.python_version(), "versions": versions,
              "converter_sha256": digest(Path(inspect.getfile(from_ppc)).read_bytes()),
              "source_file_sha256": {name: digest(path.read_bytes()) for name, path in
                                     (("unity-tap", fixture), ("case6ww", Path(inspect.getfile(case6ww))),
                                      ("case24_ieee_rts", Path(inspect.getfile(case24_ieee_rts))))},
              "cases": cases, "states": states}
    args.out.write_bytes(encoded(result) + b"\n")
    print("RELEASE_ENV " + json.dumps({k: v for k, v in result.items() if k not in {"cases", "states"}}))
    for state in states:
        report = state.get("report", {})
        print("UPSTREAM_CELL " + json.dumps({"release": args.release, "network": state["network"],
              "profile": state["profile"], "status": state["status"], "error": state.get("error"),
              "decision": report.get("decision"), "failing_checks": report.get("failing_checks"),
              "max_residuals": report.get("max_residuals"), "http": state.get("http"),
              "request_sha256": state.get("request_sha256"), "reason": report.get("reason")}))


if __name__ == "__main__":
    main()
