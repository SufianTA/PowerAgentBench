"""Measure unmodified held-out PGLib files with three independent native runs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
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
PGLIB = Path(os.environ["PGLIB_DIR"])
PREVIOUS = {"pglib_opf_case2312_goc.m", "pglib_opf_case2383wp_k.m",
            "pglib_opf_case2848_rte.m", "pglib_opf_case2853_sdet.m", "pglib_opf_case2869_pegase.m"}
ARMS = ("matpower", "stock", "patched")
TOL = 1e-6


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def select(cases):
    seen = {r["topology_sha256"] for r in cases if r["outcome"] == "assessed"
            and (r["buses"] <= 2000 or r["path"] in PREVIOUS)}
    eligible = [r for r in cases if r["outcome"] == "assessed" and 2000 < r["buses"] <= 12000
                and r["path"] not in PREVIOUS and r["topology_sha256"] not in seen]
    selected = []
    for family in sorted({r["family"] for r in eligible}):
        members = [r for r in eligible if r["family"] == family]
        positives = [r for r in members if r["positive"]]
        if not positives:
            continue
        positive = min(positives, key=lambda r: (r["buses"], r["path"]))
        chosen = [positive]
        negatives = [r for r in members if not r["positive"]]
        if negatives:
            chosen.append(min(negatives, key=lambda r: (abs(r["buses"] - positive["buses"]), r["path"])))
        for row in chosen:
            metadata = {key: row[key] for key in ("path", "buses", "family", "positive", "source_sha256", "topology_sha256")}
            metadata["exposed_buses"] = len(row["exposed_buses"])
            selected.append(metadata)
    return selected


def file(name, suffix):
    return OUT / (name + "-" + suffix)


def save_state(name, arm, bus_ids, vm, pairs, power):
    if not np.isfinite(power).all() or not np.isfinite(vm).all():
        raise ValueError("Nonfinite native solved state")
    np.savez_compressed(file(name, arm + ".npz"), bus_ids=bus_ids, vm=vm, pairs=pairs, power=power)


def worker(record, arm):
    name = Path(record["path"]).stem
    row = {"status": "unavailable", "stage": "source"}
    if hashlib.sha256((PGLIB / record["path"]).read_bytes()).hexdigest() != record["source_sha256"]:
        raise ValueError("Unexpected source digest")
    if arm == "matpower":
        subprocess.run(["octave-cli", "--quiet", str(HERE/"reference.m")], env={**os.environ, "CASE_NAME":name}, check=True)
    try:
        raw = loadmat(file(name, "source.mat"), simplify_cells=True)["mpc"]
        bus, gen, branch = [np.atleast_2d(raw[k]) for k in ("bus", "gen", "branch")]
        base = float(raw["baseMVA"])
        if arm == "matpower":
            row["stage"] = "solve"
            error = file(name, "reference.error")
            if error.is_file():
                raise ValueError(error.read_text())
            res = loadmat(file(name, "ref.mat"))
            if not bool(res["ok"].item()):
                raise ValueError("Newton did not converge within 50 iterations")
            if not np.array_equal(res["bus_result"][:, 0], bus[:, 0]) or not np.array_equal(res["branch_result"][:,:2], branch[:,:2]):
                raise ValueError("Reference input and result identities disagree")
            vm, power = res["bus_result"][:,7], res["branch_result"][:,13:17] / base
        else:
            sys.path.insert(0, os.environ["PROJECTOR_DIR"])
            from measure import from_ppc, pp, project
            ppc = {"version":"2", "baseMVA":base, "bus":bus.copy(), "gen":gen.copy(), "branch":branch.copy()}
            row.update(stage="convert", converter_sha256=hashlib.sha256(Path(inspect.getfile(from_ppc)).read_bytes()).hexdigest(),
                       pandapower=pp.__version__)
            net = from_ppc(ppc, f_hz=60, validate_conversion=False)
            by_bus = {int(b[0]): b for b in bus}
            ordered = [by_bus[i] for i in net.bus.index]
            row["stage"] = "solve"
            pp.runpp(net, algorithm="nr", init="auto", init_vm_pu=np.array([b[7] for b in ordered]),
                     init_va_degree=np.array([b[8] for b in ordered]), calculate_voltage_angles=True, trafo_model="pi",
                     numba=False, lightsim2grid=False, enforce_q_lims=False, max_iteration=50, tolerance_mva=1e-9)
            row["stage"] = "project"
            model = {"version":"2", "baseMVA":base, "bus":bus.tolist(), "gen":gen.tolist(), "branch":branch.tolist()}
            state,_ = project(model, net)
            if state["bus_ids"] != bus[:,0].astype(int).tolist():
                raise ValueError("Native bus identity mismatch")
            vm = np.array(state["vm_pu"])
            power = np.column_stack([state["branch_from_mva"],state["branch_to_mva"]]) / base
        save_state(name, arm, bus[:,0], vm, branch[:,:2], power)
        row.update(status="assessed", stage="complete")
    except Exception as exc:
        row["reason"] = f"{type(exc).__name__}: {exc}"
    dump(file(name, arm + ".json"), row)


def launch(record, arm):
    name = Path(record["path"]).stem
    try:
        subprocess.run([sys.executable, str(Path(__file__).resolve()), "worker", arm, name], timeout=180, check=True)
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
        reason = "180-second deadline" if isinstance(exc, subprocess.TimeoutExpired) else f"worker exit {exc.returncode}"
        dump(file(name, arm + ".json"), {"status":"unavailable", "stage":"worker", "reason":reason})


def difference(name, a, b):
    paths = [file(name, label + ".npz") for label in (a,b)]
    if not all(p.is_file() for p in paths):
        return None
    with np.load(paths[0]) as x, np.load(paths[1]) as y:
        if not all(np.array_equal(x[k],y[k]) for k in ("bus_ids","pairs")):
            raise ValueError("Native state identities differ")
        voltage = abs(x["vm"] - y["vm"])
        terminals = abs(x["power"] - y["power"])
        i,j = np.unravel_index(np.argmax(terminals), terminals.shape)
        return {"max_vm_pu":float(voltage.max()), "worst_vm_bus":int(x["bus_ids"][voltage.argmax()]),
                "max_terminal_pu":float(terminals[i,j]), "worst_terminal_row_1based":int(i)+1,
                "worst_terminal_field":("p_from","q_from","p_to","q_to")[j],
                "agreement":bool(max(voltage.max(),terminals.max()) <= TOL)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    args = sys.argv[1:]
    roster_path = OUT / "selection.json"
    if args == ["select"]:
        roster = select(json.loads((HERE.parent / "census.json").read_bytes())["cases"])
        dump(roster_path, roster)
        print(json.dumps(roster), flush=True)
        return
    roster = json.loads(roster_path.read_bytes())
    if args[0] == "worker":
        worker(next(r for r in roster if Path(r["path"]).stem == args[2]), args[1])
    elif args == ["assemble"]:
        for row in roster:
            name = Path(row["path"]).stem
            row["native"] = {arm:json.loads(file(name,arm+".json").read_bytes()) for arm in ARMS}
            row["comparisons"] = {a+"_versus_"+b:difference(name,a,b) for a,b in
                                  (("stock","matpower"),("patched","matpower"),("patched","stock"))}
        dump(OUT / "results.json", {"protocol_commit":"c6d0fdab2fc237297f02d2630f3ebbafc5ebe08e",
                                    "runner":os.environ["GITHUB_SHA"], "selected":roster})
    elif len(args) == 1 and args[0] in ARMS:
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda row: launch(row,args[0]),roster))
    else:
        raise ValueError("Expected select, worker, engine name or assemble")


if __name__ == "__main__":
    main()
