"""Compare unmodified upstream converters under the historical transformer study profile."""
import argparse
import base64
from collections import Counter
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
import zlib


HERE = Path(__file__).resolve().parent
PRODUCT = Path(os.environ["PRODUCT"]).resolve()
STUDY = PRODUCT / "research/source_validation"
OUT = Path(os.environ["TRIAL_OUT"]).resolve()
MP = Path(os.environ["MATPOWER_ROOT"]).resolve()
REAL = ["case300", "case1888rte"]


def fixture_cases():
    ledger = json.loads((STUDY / "transformer/ablation.json").read_bytes())
    cases = {r["name"].replace("-", "_"): r["fixture"] for r in ledger["cases"] if r["design"] == "constructed"}
    if list(cases) != [f"fixture_{i:02d}" for i in range(1, 21)]:
        raise ValueError("The original twenty-fixture panel changed")
    return cases


def prepare_sources():
    cases = fixture_cases()
    for name, case in cases.items():
        lines = [f"function mpc = {name}", "mpc.version = '2';", f"mpc.baseMVA = {case['baseMVA']!r};"]
        for key in ("bus", "gen", "branch"):
            lines.append(f"mpc.{key} = [")
            lines.extend(" ".join(repr(x) for x in row) + ";" for row in case[key])
            lines.append("];")
        path = MP / "data" / (name + ".m")
        with path.open("x") as stream:
            stream.write("\n".join(lines) + "\n")
    Path(os.environ["PANEL_FILE"]).write_text("\n".join([*REAL, *cases]) + "\n")


def reading_controls(n, net, case, reference, port, validate):
    """Test one change in one exported native meter at a time on a two-bus positive control."""
    controls = []
    for label, family, field in (("clean", None, None), ("generator_P", "ext_grid", "p_mw"),
                                 ("generator_Q", "ext_grid", "q_mvar"), ("branch_P", "trafo", "p_hv_mw")):
        table = net["res_" + family] if family else None
        if table is not None:
            if len(table) != 1:
                raise ValueError(f"Unexpected fixture native topology for {family}")
            idx = table.index[0]
            original = table.at[idx, field]
            table.at[idx, field] = original + 1.0
        try:
            match = bool(validate(reference, net))
            observed, _ = n.project(case, net)
            report = n.post(port, case, n.json_observations(observed, []), "fixture_01-control-" + label)
            controls.append({"label": label, "table": None if family is None else "res_" + family, "field": field,
                             "increment": 0.0 if family is None else 1.0, "native_match": match,
                             "decision": report["decision"], "failing_checks": report["failing_checks"],
                             "max_residuals": report["max_residuals"], "request_sha256": report["request_sha256"]})
        finally:
            if table is not None:
                table.at[idx, field] = original
    return controls


def native_stock(n, case, name, ref, port, row):
    import numpy as np
    from pandapower.converter.pypower.from_ppc import validate_from_ppc
    row["stage"] = "convert"
    raw = {**case, **{key: np.array(case[key], dtype=float, copy=True) for key in n.FIELDS}}
    net = n.from_ppc(raw, f_hz=60, validate_conversion=False)
    row["stage"] = "solve"
    row["converged"] = False
    start = {"init": "flat"}
    if name == "case1888rte":
        source = {int(b[0]): b for b in case["bus"]}
        ordered = [source[int(i)] for i in net.bus.index]
        start = {"init": "auto", "init_vm_pu": np.array([b[7] for b in ordered]),
                 "init_va_degree": np.array([b[8] for b in ordered])}
    n.pp.runpp(net, algorithm="nr", calculate_voltage_angles=True, numba=False, lightsim2grid=False,
               trafo_model="pi", enforce_q_lims=False, max_iteration=50, tolerance_mva=1e-9, **start)
    row["converged"] = bool(net.converged)
    if not net.converged:
        raise RuntimeError("pandapower returned an unconverged network")
    row["stage"] = "native_validation"
    try:
        row["upstream_validate_from_ppc"] = {"matched": bool(validate_from_ppc(ref, net))}
    except Exception as exc:
        row["upstream_validate_from_ppc"] = {"error": f"{type(exc).__name__}: {exc}"}
    if name == "fixture_01":
        row["reading_controls"] = reading_controls(n, net, case, ref, port, validate_from_ppc)
    row["stage"] = "project"
    state, _ = n.project(case, net)
    row["stage"] = "compare"
    return state


def measure():
    import inspect
    import numpy as np
    from scipy.io import loadmat
    sys.path[:0] = [str(STUDY / "native"), str(STUDY / "transformer")]
    import run_panel as n
    import trial

    cases = fixture_cases()
    versions = {pkg: metadata.version(pkg) for pkg in ("pandapower", "pandas", "scipy", "numpy", "PYPOWER")}
    if versions["pandapower"] != os.environ["EXPECTED_PP_VERSION"]:
        raise ValueError(f"Unexpected installed version {versions}")
    state = {"schema": 1, "arm": os.environ["NATIVE_ARM"], "source_revision": os.environ["UPSTREAM_REF"],
             "runner_commit": os.environ["GITHUB_SHA"], "python": platform.python_version(), "versions": versions,
             "matpower_revision": "1a828c7af590714499284e36ee9c81273388c594",
             "installed_converter_sha256": n.sha(Path(inspect.getfile(n.from_ppc)).read_bytes()), "rows": []}
    with tempfile.TemporaryDirectory() as tmp, n.running_server(Path(tmp) / "audit.sqlite") as port:
        for name in [*REAL, *cases]:
            stage = "source"
            row = {"name": name, "stage": stage, "initialization": "source" if name == "case1888rte" else "flat"}
            state["rows"].append(row)
            try:
                src = loadmat(OUT / (name + "-source.mat"), simplify_cells=True)["mpc"]
                case = n.source_case(src)
                if name in cases and case != cases[name]:
                    raise ValueError("MATPOWER source import changed the constructed fixture")
                row.update(case_sha256=n.sha(n.encoded(case)), source_file_sha256=n.sha((MP / "data" / (name + ".m")).read_bytes()),
                           buses=len(case["bus"]), branches=len(case["branch"]))
                row["stage"] = "matpower_reference"
                mpstate = n.matpower_state(name, case)
                data = loadmat(OUT / (name + "-matpower.mat"), simplify_cells=True)["solution"]
                reference = {"version": "2", "baseMVA": case["baseMVA"],
                             **{key: np.atleast_2d(data[key]) for key in n.FIELDS}}
                row["matpower_converged"] = True
                row["matpower_own_state"] = n.extreme(case, range(1, row["branches"] + 1),
                                                     n.source_terminals(case, mpstate), n.terminal_array(mpstate))
                if state["arm"] == "release-adapter":
                    row["stage"] = "adapter"
                    metrics, observed = trial.runarm(name, case, "candidate", port, source_start=name == "case1888rte")
                    row.update(converged=True, decision=metrics["decision"], reason=metrics.get("reason"),
                               request_sha256=metrics["request_sha256"])
                else:
                    observed = native_stock(n, case, name, reference, port, row)
                    receipt = n.post(port, case, n.json_observations(observed, []), name + "-stock")
                    row.update(decision=receipt["decision"], reason=receipt.get("reason"),
                               request_sha256=receipt["request_sha256"])
                row["stage"] = "score"
                actual = n.terminal_array(observed)
                predicted = n.source_terminals(case, observed)
                row["own_state"] = n.extreme(case, range(1, row["branches"] + 1), predicted, actual)
                row["over_1e_6_pu"] = int(np.sum(np.max(abs(actual - predicted), axis=1) > 1e-6 * case["baseMVA"]))
                row["versus_matpower"] = n.between(case, {"eligible": []}, mpstate, observed)
                row.update(stage="complete", status="assessed")
            except Exception as exc:
                row.update(status="unavailable", exception=type(exc).__name__, reason=str(exc))
            print(name, row["stage"], row.get("decision"), row.get("reason"), flush=True)
    path = OUT / "comparison.json"
    n.save(path, state)
    print("NATIVE_UPSTREAM " + base64.b64encode(zlib.compress(path.read_bytes(), 9)).decode())
    print("Stages", Counter(item["stage"] for item in state["rows"]))
    if not all(r["stage"] in {"solve", "complete"} for r in state["rows"]):
        raise ValueError("Measurement failed outside the native solve; inspect attempt ledger.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "measure"])
    if parser.parse_args().command == "prepare":
        prepare_sources()
    else:
        measure()
