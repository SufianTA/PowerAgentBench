"""One registered representation pair per larger-network family; preserve the complete attempt ledger."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.io import loadmat

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ["STUDY_OUT"])
PGLIB = Path(os.environ["PGLIB_ROOT"])
COHORT = json.loads((HERE / "cohort.json").read_text())
SELECTED = [r for r in COHORT if r["selected"]]
ARMS = ("matpower", "stock", "patched")
VARIANTS = ("original", "duplicate")
TOL = 1e-6


def path(name, tail):
    return OUT / (name + "-" + tail)


def dump(target, value):
    target.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def save_state(name, arm, variant, vm, power):
    if not np.isfinite(vm).all() or not np.isfinite(power).all():
        raise ValueError("Nonfinite native observations")
    np.savez_compressed(path(name, arm + "-" + variant + ".npz"), vm=vm, power=power)


def case_source(name, variant):
    return loadmat(path(name, variant + "-source.mat"), simplify_cells=True)


def ref_attempt(name, variant):
    err = path(name, variant + "-error")
    try:
        subprocess.run(["octave-cli", "--quiet", str(HERE / "reference.m")], check=True, timeout=150,
                       env={**os.environ, "CASE_NAME": name, "REPRESENTATION": variant})
        if path(name, "ineligible").exists():
            return {"status": "skipped", "reason": "No qualifying source PV bus"}
        if err.exists():
            return {"status": "unavailable", "reason": err.read_text()}
        data = loadmat(path(name, variant + "-reference.mat"))
        if not bool(data["ok"].item()):
            return {"status": "unavailable", "reason": "Newton did not converge in 50 iterations"}
        case = case_source(name, variant)["mpc"]
        bus, branch = data["bus_result"], data["branch_result"]
        assert np.array_equal(bus[:, 0], case["bus"][:, 0])
        assert np.array_equal(branch[:, :2], case["branch"][:, :2])
        save_state(name, "matpower", variant, bus[:, 7], branch[:, 13:17] / float(case["baseMVA"]))
        return {"status": "assessed"}
    except subprocess.TimeoutExpired:
        return {"status": "unavailable", "reason": "150-second deadline"}
    except Exception as exc:
        return {"status": "unavailable", "reason": f"{type(exc).__name__}: {exc}"}


def reference(record):
    name = record["path"][:-2]
    raw = (PGLIB / record["path"]).read_bytes()
    assert sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == record["blob"]
    row = {**record, "source_sha256": sha256(raw).hexdigest()}
    original = ref_attempt(name, "original")
    duplicate = {"status": "skipped", "reason": "Unobserved original reference"}
    if original["status"] == "assessed":
        duplicate = ref_attempt(name, "duplicate")
        if path(name, "duplicate-source.mat").exists():
            src, dup = (case_source(name, x) for x in VARIANTS)
            m0, m1 = src["mpc"], dup["mpc"]
            bus, ins = int(dup["bus"]), int(dup["row"]) - 1
            assert np.array_equal(m0["gen"], np.delete(m1["gen"], ins, axis=0))
            assert np.array_equal(m1["gen"][ins, :7], m1["gen"][ins+1, :7])
            assert np.array_equal(m1["gen"][ins, 8:], m1["gen"][ins+1, 8:]) and m1["gen"][ins, 7] == 0
            assert np.array_equal(m0["bus"], m1["bus"]) and np.array_equal(m0["branch"], m1["branch"])
            assert len(m0["bus"]) == record["buses"]
            row.update(selected_bus=bus, inserted_gen_row_1based=ins+1,
                       online_vg=float(m0["gen"][ins, 5]), online_pg=float(m0["gen"][ins, 1]),
                       original_generator_count=len(m0["gen"]), branches=len(m0["branch"]))
    row["matpower"] = {"original": original, "duplicate": duplicate}
    dump(path(name, "reference.json"), row)


def worker(name, variant, arm):
    sys.path.insert(0, str(Path(os.environ["PROJECTOR_DIR"])))
    from measure import from_ppc, pp, project
    raw = case_source(name, variant)["mpc"]
    case = {"baseMVA": float(raw["baseMVA"]), "version": "2",
            **{k: np.atleast_2d(raw[k]).tolist() for k in ("bus", "gen", "branch")}}
    ppc = {**case, **{k: np.asarray(case[k], dtype=float) for k in ("bus", "gen", "branch")}}
    source = Path(inspect.getfile(from_ppc)).read_bytes()
    assert source == Path("upstream/pandapower/converter/pypower/from_ppc.py").read_bytes()
    row = {"status": "unavailable", "stage": "convert", "converter_sha256": sha256(source).hexdigest(),
           "version": pp.__version__}
    try:
        net = from_ppc(ppc, f_hz=60, validate_conversion=False)
        selected_bus = json.loads(path(name, "reference.json").read_text())["selected_bus"]
        row["roles"] = []
        for i, gen in enumerate(case["gen"]):
            if gen[0] == selected_bus:
                r = net._from_ppc_lookups["gen"].loc[i]
                device = net[str(r.element_type)].loc[int(r.element)]
                row["roles"].append({"source_row": i+1, "source_online": bool(gen[7]),
                                     "kind": str(r.element_type), "native_online": bool(device.in_service)})
        bus = {int(r[0]): r for r in case["bus"]}
        ordered = [bus[i] for i in net.bus.index]
        row["stage"] = "solve"
        pp.runpp(net, algorithm="nr", init="auto", init_vm_pu=np.array([b[7] for b in ordered]),
                 init_va_degree=np.array([b[8] for b in ordered]), calculate_voltage_angles=True,
                 numba=False, lightsim2grid=False, trafo_model="pi", enforce_q_lims=False,
                 max_iteration=50, tolerance_mva=1e-9)
        row["stage"] = "project"
        state, _ = project(case, net)
        assert state["bus_ids"] == [int(x[0]) for x in case["bus"]]
        power = np.column_stack([state["branch_from_mva"],state["branch_to_mva"]]) / case["baseMVA"]
        save_state(name, arm, variant, np.asarray(state["vm_pu"]), power)
        row.update(status="assessed", stage="complete")
    except Exception as exc:
        row["reason"] = f"{type(exc).__name__}: {exc}"
    dump(path(name, arm + "-" + variant + ".json"), row)


def native(job):
    name, variant, arm = job
    ref = json.loads(path(name, "reference.json").read_text())
    target = path(name, arm + "-" + variant + ".json")
    if "selected_bus" not in ref:
        dump(target, {"status": "skipped", "reason": ref["matpower"]["duplicate"].get("reason", "No eligible pair")})
        return
    try:
        subprocess.run([sys.executable, str(Path(__file__).resolve()), "worker", name, variant, arm],
                       check=True, timeout=150)
    except subprocess.TimeoutExpired:
        dump(target, {"status": "unavailable", "reason": "150-second deadline"})


def delta(name, first, second):
    files = [path(name, arm + "-" + variant + ".npz") for arm, variant in (first, second)]
    if not all(p.exists() for p in files):
        return None
    x, y = [np.load(p) for p in files]
    vm, power = [float(np.abs(x[k] - y[k]).max()) for k in ("vm", "power")]
    return {"max_vm_pu": vm, "max_terminal_pu": power, "pass": max(vm, power) <= TOL}


def assemble():
    rows = []
    for selected in SELECTED:
        name = selected["path"][:-2]
        row = json.loads(path(name, "reference.json").read_text())
        for arm in ARMS[1:]:
            row[arm] = {v: json.loads(path(name, arm + "-" + v + ".json").read_text()) for v in VARIANTS}
        row["invariance"] = {a: delta(name, (a, "original"), (a, "duplicate")) for a in ARMS}
        row["versus_matpower"] = {a: {v: delta(name, (a, v), ("matpower", v)) for v in VARIANTS} for a in ARMS[1:]}
        rows.append(row)
    dump(OUT / "permutation.json", {"schema": 1, "runner": os.environ["GITHUB_SHA"],
         "preregistration": "afd4d0aa5abcb7fdb43c5abc5c909233ab83a5da",
         "selection": "209e6f193fb7a882c13cb42f9a77aeacd1802cab", "cases": rows})


if __name__ == "__main__":
    mode = sys.argv[1]
    OUT.mkdir(parents=True, exist_ok=True)
    if mode == "worker":
        worker(*sys.argv[2:])
    elif mode == "assemble":
        assemble()
    else:
        with ThreadPoolExecutor(max_workers=3) as pool:
            if mode == "reference":
                list(pool.map(reference, SELECTED))
            elif mode in ARMS[1:]:
                list(pool.map(native, [(r["path"][:-2], v, mode) for r in SELECTED for v in VARIANTS]))
            else:
                raise ValueError(mode)
