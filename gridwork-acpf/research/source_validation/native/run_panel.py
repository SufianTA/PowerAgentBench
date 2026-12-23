"""Prespecified native converter comparison. Run after exporting the native .mat files."""
import hashlib
import inspect
import json
import os
import platform
import sys
import tempfile
from importlib import metadata
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np
from scipy.io import loadmat
from pypower.makeYbus import makeYbus

PRODUCT = Path(os.environ["PRODUCT"]).resolve()
OUT = Path(os.environ["TRIAL_OUT"]).resolve()
PANEL = Path(os.environ["PANEL_FILE"]).read_text().split()
sys.path[:0] = [str(PRODUCT), str(PRODUCT / "research/adapter_revision_trial/upstream")]
from measure import encoded, from_ppc, pp, project
from regulation_audit.pandapower_adapter import prepare_pandapower_case
from system.test_server import running_server

ARMS = ("matpower", "stock", "tap_only")
FIELDS = ("bus", "gen", "branch")
ANCILLARY = {"areas", "gencost", "bus_name", "genfuel", "gentype"}
TOL = 1e-6
INITIALIZATION = os.getenv("NATIVE_INITIALIZATION", "flat")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    path.write_bytes(encoded(value) + b"\n")


def json_observations(value, missing, path=""):
    """Preserve unavailable native readings as JSON nulls with explicit paths."""
    if isinstance(value, dict):
        return {k: json_observations(v, missing, path + "/" + k) for k, v in value.items()}
    if isinstance(value, list):
        return [json_observations(v, missing, path + "/" + str(i)) for i, v in enumerate(value)]
    if isinstance(value, float) and not np.isfinite(value):
        missing.append({"path": path, "native_value": str(value)})
        return None
    return value


def source_case(source):
    unknown = set(source) - {"version", "baseMVA", *FIELDS} - ANCILLARY
    if unknown:
        raise ValueError(f"Unmodeled source fields: {sorted(unknown)}")
    case = {"version": str(source["version"]), "baseMVA": float(source["baseMVA"])}
    if case["version"] != "2":
        raise ValueError("Expected MATPOWER v2")
    for key in FIELDS:
        values = np.atleast_2d(source[key]).astype(float).tolist()
        for row in values:
            for i, x in enumerate(row):
                if np.isfinite(x):
                    continue
                if key == "gen" and ((i in (3, 8) and x == np.inf) or (i in (4, 9) and x == -np.inf)):
                    # JSON has no infinity token. Preserve open P and Q bounds
                    # using the sign-bearing strings that round-trip to float.
                    row[i] = "+inf" if x > 0 else "-inf"
                else:
                    raise ValueError(f"Cannot represent {key} column {i + 1} value {x}")
        case[key] = values
    return case


def strata(case):
    kv = {int(b[0]): b[9] for b in case["bus"]}
    rows = {k: [] for k in ("offline_branch", "off_nominal_online", "low_to_high_online",
                            "eligible", "unsupported_reversed", "phase_shift_online")}
    for i, r in enumerate(case["branch"], 1):
        if not r[10]:
            rows["offline_branch"].append(i)
            continue
        if r[9]:
            rows["phase_shift_online"].append(i)
        if r[8] not in (0, 1):
            rows["off_nominal_online"].append(i)
        if kv[int(r[0])] < kv[int(r[1])]:
            rows["low_to_high_online"].append(i)
            if r[8] not in (0, 1) or r[9] != 0:
                group = "eligible" if r[8] > 0 and r[4] == r[9] == 0 else "unsupported_reversed"
                rows[group].append(i)
    rows["offline_gen"] = [i for i, g in enumerate(case["gen"], 1) if not g[7]]
    return rows


def matpower_state(name, case):
    prefix = OUT / f"{name}-matpower"
    if prefix.with_suffix(".error").exists():
        raise ValueError(prefix.with_suffix(".error").read_text())
    data = loadmat(prefix.with_suffix(".mat"), simplify_cells=True)
    if not data["ok"]:
        raise ValueError("MATPOWER Newton did not converge")
    bus, gen, branch = (np.atleast_2d(data["solution"][k]) for k in FIELDS)
    for key, cols, arr in (("bus", [0], bus), ("gen", [0, 7], gen), ("branch", [0, 1, 10], branch)):
        if not np.array_equal(arr[:, cols], np.asarray(case[key], dtype=float)[:, cols]):
            raise ValueError(f"MATPOWER changed {key} source row order or availability")
    ids = bus[:, 0].astype(int).tolist()
    total = np.zeros((len(bus), 2))
    idx = {n: i for i, n in enumerate(ids)}
    for row in gen:
        if row[7] > 0:
            total[idx[int(row[0])]] += row[1:3]
    return {"converged": True, "bus_ids": ids, "vm_pu": bus[:, 7].tolist(),
            "va_deg": bus[:, 8].tolist(), "generation_by_bus_mva": total.tolist(),
            "branch_from_mva": branch[:, [13, 14]].tolist(), "branch_to_mva": branch[:, [15, 16]].tolist()}


def terminal_array(state):
    return np.concatenate([np.asarray(state[k]) for k in ("branch_from_mva", "branch_to_mva")], axis=1)


def source_terminals(case, state):
    bus = np.asarray(case["bus"], dtype=float).copy()
    branch = np.asarray(case["branch"], dtype=float).copy()
    ids = bus[:, 0].astype(int).tolist()
    if ids != state["bus_ids"]:
        raise ValueError("Unable to reconcile bus identities at source terminal check")
    index = {n: i for i, n in enumerate(ids)}
    f = [index[int(n)] for n in branch[:, 0]]
    t = [index[int(n)] for n in branch[:, 1]]
    bus[:, 0] = np.arange(len(bus))
    branch[:, 0], branch[:, 1] = f, t
    _, yf, yt = makeYbus(case["baseMVA"], bus, branch)
    v = np.asarray(state["vm_pu"]) * np.exp(1j * np.deg2rad(state["va_deg"]))
    sf = case["baseMVA"] * v[f] * (yf @ v).conj()
    st = case["baseMVA"] * v[t] * (yt @ v).conj()
    return np.column_stack([sf.real, sf.imag, st.real, st.imag])


def extreme(case, rows, reference, observed):
    if not rows:
        return None
    indices = np.asarray(rows) - 1
    diff = np.abs((observed - reference)[indices])
    if not np.isfinite(diff).all():
        raise ValueError("Nonfinite terminal comparison")
    pos, c = np.unravel_index(diff.argmax(), diff.shape)
    i = int(indices[pos])
    return {"row": i + 1, "side": ("from", "to")[c // 2], "bus": int(case["branch"][i][c // 2]),
            "component": ("P", "Q")[c % 2], "unit": ("MW", "MVAr")[c % 2],
            "reference": float(reference[i, c]), "reported": float(observed[i, c]),
            "abs_delta": float(diff[pos, c]), "abs_delta_pu": float(diff[pos, c] / case["baseMVA"])}


def post(port, case, state, stem):
    raw = encoded({"case": case, "solution": state, "profile": "basic", "tolerance": TOL})
    req = Request(f"http://127.0.0.1:{port}/api/regulation-audit", raw, {"Content-Type": "application/json"})
    try:
        response = urlopen(req, timeout=90)
    except HTTPError as exc:
        response = exc
    with response:
        report = json.load(response)
        code = response.status
    save(OUT / (stem + "-receipt.json"), report)
    if report.get("request_sha256") != sha(raw):
        raise ValueError(f"Unbound HTTP response {code}: {report.get('error')}")
    if report.get("decision") not in ("accepted", "inconsistent", "indeterminate"):
        raise ValueError(f"Unknown HTTP admission response {code}")
    return {"decision": report["decision"], "reason": report.get("reason"), "http": code,
            "failing_checks": report.get("failing_checks"), "max_residuals": report.get("max_residuals"),
            "request_sha256": sha(raw)}


def preserve_native(net, stem):
    names = ["bus", "gen", "ext_grid", "sgen", "line", "trafo", "impedance"]
    tables = {name: json.loads(net[name].to_json(orient="split", double_precision=15))
              for kind in names for name in (kind, "res_" + kind) if name in net}
    tables["source_lookups"] = {k: json.loads(v.to_json(orient="split")) for k, v in net._from_ppc_lookups.items()}
    save(OUT / (stem + "-tables.json"), tables)


def measure(name, case, groups, arm, row, port, *, diagnostic_bounds=None):
    stem = name + "-" + arm
    row["stage"] = "solve"
    if arm == "matpower":
        state = matpower_state(name, case)
    else:
        row["stage"] = "prepare"
        converted = case
        if arm == "tap_only":
            try:
                converted, changes = prepare_pandapower_case(case, aggregate_pv=False)
            except ValueError as exc:
                row.update(status="unsupported_adapter", reason=str(exc))
                return None
            row["reoriented"] = changes["reoriented_branches_1based"]
            if row["reoriented"] != groups["eligible"]:
                raise ValueError("Native adapter changed a different source row set")
        else:
            row["reoriented"] = []
        ppc = {**converted, **{k: np.array(converted[k], dtype=float, copy=True) for k in FIELDS}}
        if diagnostic_bounds is not None:
            if arm != "tap_only" or name != "case59" or INITIALIZATION != "flat":
                raise ValueError("Bound controls apply only to the registered Australian flat-start arm")
            columns = {"bounded_q": [(3, 1e6), (4, -1e6)], "bounded_pmax": [(8, 1e6)]}[diagnostic_bounds]
            row["bound_edits"] = []
            for col, value in columns:
                indices = np.flatnonzero(~np.isfinite(ppc["gen"][:, col]))
                row["bound_edits"].append({"column_1based": col + 1, "rows_1based": (indices + 1).tolist(),
                                           "new_value": value})
                ppc["gen"][indices, col] = value
        row["stage"] = "convert"
        net = from_ppc(ppc, f_hz=60, validate_conversion=False)
        row["stage"] = "solve"
        start = {"init": "flat"}
        if INITIALIZATION == "source":
            by_id = {int(b[0]): b for b in case["bus"]}
            ordered = [by_id[int(i)] for i in net.bus.index]
            start = {"init": "auto", "init_vm_pu": np.array([b[7] for b in ordered]),
                     "init_va_degree": np.array([b[8] for b in ordered])}
        elif INITIALIZATION != "flat":
            raise ValueError(f"Unknown initialization mode: {INITIALIZATION}")
        pp.runpp(net, algorithm="nr", calculate_voltage_angles=True, **start, numba=False,
                 lightsim2grid=False, enforce_q_lims=False, trafo_model="pi", max_iteration=50, tolerance_mva=1e-9)
        if not net.converged:
            raise ValueError("pandapower Newton did not converge")
        row["stage"] = "project"
        preserve_native(net, stem)
        state, mapping = project(case, net)
        missing = []
        state = json_observations(state, missing)
        row["missing_observations"] = missing
        mapping = json_observations(mapping, [])
        save(OUT / (stem + "-mapping.json"), mapping)
        row["native_reversed_count"] = sum(m["source_buses"] != m["native_buses"] for m in mapping["branch"])

    row["stage"] = "source_check"
    save(OUT / (stem + "-state.json"), state)
    observed = terminal_array(state)
    expected = source_terminals(case, state)
    rows = list(range(1, 1 + len(expected)))
    row["worst_source"] = extreme(case, rows, expected, observed)
    for k in ("eligible", "offline_branch", "unsupported_reversed"):
        row["worst_" + k] = extreme(case, groups[k], expected, observed)
    row["branch_rows_over_threshold"] = (np.flatnonzero(np.max(abs(expected - observed), axis=1) >
                                                         TOL * case["baseMVA"]) + 1).tolist()
    save(OUT / (stem + "-source-terminals.json"), {
        "fields": ["P_from_MW", "Q_from_MVAr", "P_to_MW", "Q_to_MVAr"], "source": expected.tolist()})
    row["stage"] = "http"
    row.update(post(port, case, state, stem), status="assessed")
    return state


def between(case, groups, first, second):
    delta = np.abs(np.asarray(first["vm_pu"]) - second["vm_pu"])
    i = int(delta.argmax())
    reference, observed = terminal_array(first), terminal_array(second)
    return {"max_vm_pu": float(delta[i]), "bus": first["bus_ids"][i],
            "terminal": extreme(case, list(range(1, len(reference) + 1)), reference, observed),
            "eligible_terminal": extreme(case, groups["eligible"], reference, observed)}


def main():
    summary = {"panel": PANEL, "pandapower_initialization": INITIALIZATION,
               "rows": [], "cases": {}, "comparisons": {}, "environment": {
        "python": platform.python_version(), "runner_commit": os.environ.get("GITHUB_SHA"),
        "product_commit": "2a7f85fbba56c276a89776dc578eb31207eef66e",
        "matpower_commit": "1a828c7af590714499284e36ee9c81273388c594",
        "versions": {p: metadata.version(p) for p in ("pandapower", "PYPOWER", "pandas", "numpy", "scipy")},
        "converter_sha256": sha(Path(inspect.getfile(from_ppc)).read_bytes())}}
    with tempfile.TemporaryDirectory() as tmp, running_server(Path(tmp) / "audit.sqlite") as port:
        for name in PANEL:
            states = {}
            try:
                raw = loadmat(OUT / (name + "-source.mat"), simplify_cells=True)["mpc"]
                case = source_case(raw)
                groups = strata(case)
                info = {"file_sha256": sha((Path(os.environ["MATPOWER_ROOT"]) / "data" / (name + ".m")).read_bytes()),
                        "case_sha256": sha(encoded(case)), "fields": sorted(raw), "rows": groups,
                        "counts": {k: len(v) for k, v in groups.items()},
                        "buses": len(case["bus"]), "branches": len(case["branch"]), "generators": len(case["gen"])}
                summary["cases"][name] = info
                save(OUT / (name + "-source.json"), case)
            except Exception as exc:
                summary["rows"].extend({"case": name, "arm": arm, "status": "source_error", "reason": str(exc)}
                                       for arm in ARMS)
                continue
            for arm in ARMS:
                row = {"case": name, "arm": arm}
                summary["rows"].append(row)
                try:
                    states[arm] = measure(name, case, groups, arm, row, port)
                except Exception as exc:
                    row.update(status=row["stage"] + "_error", reason=f"{type(exc).__name__}: {exc}")
                if sha(encoded(case)) != info["case_sha256"]:
                    raise RuntimeError("Source case changed during measurement")
                print("PANEL_CELL", name, arm, row["status"], row.get("decision"), row.get("reason"), flush=True)
            pairs = {}
            for a, b in (("matpower", "stock"), ("matpower", "tap_only"), ("stock", "tap_only")):
                pairs[a + "_vs_" + b] = between(case, groups, states[a], states[b]) if states.get(a) and states.get(b) else None
            summary["comparisons"][name] = pairs
    if len(summary["rows"]) != len(PANEL) * len(ARMS):
        raise RuntimeError("Attempt ledger incomplete")
    save(OUT / "summary.json", summary)
    print("LEDGER_SHA256", sha((OUT / "summary.json").read_bytes()))


if __name__ == "__main__":
    main()
