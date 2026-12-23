"""Frozen external PGLib-OPF study. Launch in the directory described by the workflow."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ["TRIAL_OUT"])
PRODUCT = Path(os.environ["PRODUCT"])
PGLIB = Path(os.environ["PGLIB_ROOT"])
COHORT = json.loads((HERE / "cohort.json").read_text())
TOL = 1e-6
ARMS = ("matpower", "stock", "candidate")


def write(path, obj):
    path.write_text(json.dumps(obj, allow_nan=False, indent=2) + "\n")


def source_sha(raw):
    return sha256(raw).hexdigest()


def topology(bus_ids, endpoints):
    wiring = [sorted(int(n) for n in bus_ids),
              sorted(tuple(sorted((int(f), int(t)))) for f, t in endpoints)]
    return source_sha(json.dumps(wiring, separators=(",", ":")).encode())


def import_release():
    sys.path[:0] = [str(PRODUCT), str(PRODUCT / "research/source_validation/native"),
                    str(PRODUCT / "research/source_validation/transformer"),
                    str(PRODUCT / "research/adapter_revision_trial/upstream")]
    import run_panel
    import solve
    return run_panel, solve


def source_path(name):
    return OUT / (name + "-input.json")


def state_path(name, arm):
    return OUT / (name + "-" + arm + "-observations.json")


def row_path(name, arm):
    return OUT / (name + "-" + arm + "-outcome.json")


def source_setup():
    import numpy as np
    from scipy.io import loadmat

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "historical").mkdir(exist_ok=True)
    panel_file = Path(os.environ["PANEL_FILE"])
    panel_file.write_text("\n".join(r["case"] for r in COHORT))
    catalog = json.loads((PRODUCT / "research/source_validation/catalog/catalog.json").read_text())
    prior = [r for r in catalog["records"] if r["role"] == "model" and r["native_sizes"]["bus"][0] <= 2000]
    historical = OUT / "historical.txt"
    historical.write_text("\n".join(r["name"] for r in prior))
    subprocess.run(["octave-cli", "--quiet", str(HERE / "native.m")], check=True,
                   env={**os.environ, "PANEL_MODE": "prepare", "HISTORICAL_LIST": str(historical)})
    native, _ = import_release()
    from transformer import prepare

    known = {}
    for record in prior:
        raw = (Path(os.environ["MATPOWER_ROOT"]) / "data" / record["name"]).read_bytes()
        if source_sha(raw) != record["sha256"]:
            raise ValueError("Historical source drift: " + record["name"])
        probe = loadmat(OUT / "historical" / (record["name"] + ".mat"))
        key = topology(probe["bus_ids"].ravel(), probe["endpoints"])
        known.setdefault(key, []).append(record["name"])

    rows = []
    for record in COHORT:
        name = record["case"]
        raw = (PGLIB / (name + ".m")).read_bytes()
        blob = sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if blob != record["blob"]:
            raise ValueError("Unregistered source bytes: " + name)
        row = {**record, "source_sha256": source_sha(raw), "source_status": "loaded"}
        try:
            if (OUT / (name + "-source.error")).exists():
                raise ValueError((OUT / (name + "-source.error")).read_text())
            original = loadmat(OUT / (name + "-source.mat"), simplify_cells=True)["mpc"]
            case = native.source_case(original)
            row["source_fields"] = sorted(original)
            if len(case["bus"]) != record["buses"]:
                raise ValueError("Filename bus count differs from native case")
            write(source_path(name), case)
            rows_branch = case["branch"]
            sig = topology([r[0] for r in case["bus"]], [r[:2] for r in rows_branch])
            eligible = [r for r in rows_branch if r[10] and (r[8] not in (0, 1) or r[9] != 0)]
            _, plan = prepare(case)
            flips = set(plan["flipped_rows"])
            charged = {r["row"] for r in plan["shunts"]}
            row.update(topology_sha256=sig, previous_topology_matches=known.get(sig, []),
                       branches=len(rows_branch), generators=len(case["gen"]), targeted_rows=len(eligible),
                       reversed_rows=len(flips), charged_rows=len(charged), affected_rows=len(flips | charged),
                       offline_branches=sum(not r[10] for r in rows_branch))
        except Exception as exc:
            row.update(source_status="unavailable", source_reason=str(exc))
        rows.append(row)
    return rows, len(prior)


def worker(name, arm):
    import numpy as np
    from scipy.io import loadmat
    native, released = import_release()
    from regulation_audit.check import audit_state

    case = json.loads(source_path(name).read_text())
    row = {"status": "unavailable", "native_converged": None, "stage": "initialize"}
    try:
        if arm == "matpower":
            row["stage"] = "solve"
            subprocess.run(["octave-cli", "--quiet", str(HERE / "native.m")], check=True,
                           env={**os.environ, "PANEL_MODE": "reference", "PANEL_CASE": name})
            row["native_converged"] = bool(loadmat(OUT / (name + "-matpower.mat"))["ok"].item())
            row["stage"] = "project" if row["native_converged"] else "solve"
            state = native.matpower_state(name, case)
        elif arm == "candidate":
            result = released.solve(source_path(name), source_start=True)
            row["native_converged"] = result["native_converged"]
            audit = result["audit"]
            row.update(audit=audit["decision"], audit_failing=audit.get("failing_checks", []))
            state = result["solution"]
            if state is None:
                row["stage"] = audit.get("stage", "solve")
                raise ValueError(audit.get("reason", "Missing solution"))
        else:
            row["stage"] = "convert"
            ppc = {**case, **{k: np.asarray(case[k], dtype=float) for k in native.FIELDS}}
            net = native.from_ppc(ppc, f_hz=60, validate_conversion=False)
            buses = {int(row[0]): row for row in case["bus"]}
            ordered = [buses[i] for i in net.bus.index]
            row["stage"] = "solve"
            try:
                native.pp.runpp(net, algorithm="nr", calculate_voltage_angles=True, init="auto",
                                init_vm_pu=np.array([b[7] for b in ordered]),
                                init_va_degree=np.array([b[8] for b in ordered]), numba=False,
                                lightsim2grid=False, trafo_model="pi", enforce_q_lims=False,
                                max_iteration=50, tolerance_mva=1e-9)
            finally:
                row["native_converged"] = bool(net.converged)
            row["stage"] = "project"
            state, _ = native.project(case, net)
        if arm != "candidate":
            audit = audit_state(case, native.json_observations(state, []), "basic", TOL)
            row.update(audit=audit["decision"], audit_failing=audit.get("failing_checks", []))
        row["stage"] = "source_check"
        expected = native.source_terminals(case, state)
        observed = native.terminal_array(state)
        if not np.isfinite(np.asarray(state["vm_pu"], dtype=float)).all() or not np.isfinite(observed.astype(float)).all():
            raise ValueError("Missing or nonfinite voltages/terminal readings")
        worst = native.extreme(case, list(range(1, len(expected) + 1)), expected, observed)
        row.update(status="assessed", max_source_pu=worst["abs_delta_pu"], source_pass=worst["abs_delta_pu"] <= TOL,
                   worst={k: worst[k] for k in ("row", "side", "bus", "component")})
        write(state_path(name, arm), {"vm_pu": state["vm_pu"], "terminals": observed.tolist()})
    except Exception as exc:
        row["reason"] = f"{type(exc).__name__}: {exc}"[:700]
    write(row_path(name, arm), row)


def attempt(job):
    name, arm = job
    log = OUT / (name + "-" + arm + ".log")
    with log.open("w") as stream:
        start = time.monotonic()
        p = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--worker", name, arm],
                             stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = p.wait(timeout=90)
            if code or not row_path(name, arm).exists():
                row = {"status": "unavailable", "stage": "worker", "native_converged": None,
                       "reason": "Worker exited " + str(code)}
            else:
                row = json.loads(row_path(name, arm).read_text())
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            row = {"status": "unavailable", "stage": "deadline", "native_converged": None,
                   "reason": "90-second per-arm limit"}
    row["wall_seconds"] = round(time.monotonic() - start, 3)
    print(name, arm, row["status"], row.get("reason", ""), flush=True)
    return name, arm, row


def main():
    import numpy as np
    rows, n_prior = source_setup()
    by_name = {r["case"]: r for r in rows}
    jobs = []
    for r in rows:
        r["arms"] = {}
        for arm in ARMS:
            if source_path(r["case"]).exists():
                jobs.append((r["case"], arm))
            else:
                r["arms"][arm] = {"status": "unavailable", "stage": "source", "native_converged": None,
                                  "reason": r.get("source_reason", "Source ineligible")}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for name, arm, measured in pool.map(attempt, jobs):
            by_name[name]["arms"][arm] = measured
    for r in rows:
        r["comparisons"] = {}
        case_base = json.loads(source_path(r["case"]).read_text())["baseMVA"] if source_path(r["case"]).exists() else None
        for arm in ("stock", "candidate"):
            r["comparisons"][arm] = None
            if any(r["arms"][a]["status"] != "assessed" for a in (arm, "matpower")):
                continue
            data = [json.loads(state_path(r["case"], a).read_text()) for a in (arm, "matpower")]
            vm, flow = [float(np.max(np.abs(np.asarray(data[0][key]) - np.asarray(data[1][key]))))
                        for key in ("vm_pu", "terminals")]
            flow /= case_base
            r["comparisons"][arm] = {"max_vm_pu": vm, "max_terminal_pu": flow,
                                      "pass": max(vm, flow) <= TOL}
    for r in rows:
        if set(r["arms"]) != set(ARMS):
            raise ValueError("Incomplete attempt roster")
        for arm in ARMS:
            if r["arms"][arm].get("stage") == "worker":
                raise RuntimeError("Study worker infrastructure failed: " + r["case"] + " " + arm)
    ledger = {"schema": 1, "runner_commit": os.environ["GITHUB_SHA"],
              "freeze_commit": "c28a96f13683f73173babe59dbac9a2453530831",
              "release_commit": "1ad34a6ae964f07a59622c236cedb815aff6a2f2",
              "pglib_commit": "dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3",
              "matpower_commit": "1a828c7af590714499284e36ee9c81273388c594",
              "prior_models_fingerprinted": n_prior, "python": platform.python_version(),
              "versions": {p: metadata.version(p) for p in ("numpy", "pandas", "scipy", "PYPOWER", "pandapower")},
              "octave": subprocess.check_output(["octave-cli", "--version"], text=True).splitlines()[0],
              "cases": rows}
    write(OUT / "ledger.json", ledger)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", nargs=2)
    args = parser.parse_args()
    if args.worker:
        worker(*args.worker)
    else:
        main()
