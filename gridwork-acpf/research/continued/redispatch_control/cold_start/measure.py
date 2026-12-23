"""Capture the actual Newton inputs and source-coordinate outcomes in all 24 runs."""
import base64
import gzip
import importlib.util
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from unittest.mock import patch

import numpy as np
import scipy
from scipy.io import loadmat

HERE = Path(__file__).resolve().parent
PEER = HERE.parent.parent / "parallel_reference"
sys.path.insert(0, str(PEER))
spec = importlib.util.spec_from_file_location("fixed_parallel_reference_runner", PEER / "measure.py")
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)
from pandapower.pf import run_newton_raphson_pf as nr
from transfer import canonical_case, encode, sha
from endpoints import summarize


def phasors(values):
    return {"vm": np.abs(values).tolist(), "va": np.angle(values, deg=True).tolist()}


def pp_run(case, rows, limits, arm):
    active = {}
    stages = []
    runpp, newton = native.pp.runpp, nr.newtonpf
    ids = np.array([int(b[0]) for b in case["bus"]])

    def start(net, *args, **kwargs):
        active["net"] = net
        return runpp(net, *args, **kwargs)

    def observe(*args, **kwargs):
        net = active["net"]
        mapping = np.asarray(net._pd2ppc_lookups["bus"])[ids]
        v0 = np.asarray(args[2])
        # All 73 source buses are in service and have a one-to-one ppci node.
        assert np.array_equal(np.sort(mapping), np.arange(len(v0)))
        stage = phasors(v0[mapping].copy())
        stages.append(stage)
        result = newton(*args, **kwargs)
        stage.update(iterations=int(result[2]), converged=bool(result[1]))
        return result

    with patch.object(native.pp, "runpp", start), patch.object(nr, "newtonpf", observe):
        record = native.run(case, rows, limits, arm)
    record.update(stages=stages, trace="pandapower.newtonpf V0")
    return record


def mp_run(stem, rows, case):
    record = json.loads(stem.with_suffix(".json").read_bytes())
    record["stages"] = []
    if not stem.with_suffix(".mat").exists():
        return record
    raw = loadmat(stem.with_suffix(".mat"), simplify_cells=True)
    assert np.array_equal(raw["order"], rows)
    if record["status"] == "assessed":
        r = raw["r"]
        record["state"] = native.source_state(r["bus"], r["branch"], r["gen"], rows)
        refs = r["bus"][r["bus"][:,1] == 3,0].astype(int).tolist()
        record["active_reference_bus"] = refs[0] if len(refs) == 1 else None
    if stem.with_suffix(".csv").exists():
        trace = np.loadtxt(stem.with_suffix(".csv"), delimiter=",")
        ix = {int(ext): i for i, ext in enumerate(raw["i2e"])}
        assert len(ix) == len(trace) == len(case["bus"])
        loc = [ix[int(b[0])] for b in case["bus"]]
        record["stages"] = [phasors((trace[:,0] + 1j*trace[:,1])[loc])]
        record["trace"] = stem.with_suffix(".kind").read_text().splitlines()
    elif stem.with_suffix(".outside").exists():
        record["outside_stack"] = stem.with_suffix(".outside").read_text().splitlines()
    return record


def main():
    folder = Path(os.environ["STUDY_DIR"])
    original_warm = json.loads(gzip.decompress((HERE.parent / "evidence.json.gz").read_bytes()))
    prior = [{"arm": r["arm"], "limits": r["limits"], "reverse": r["reverse"],
              "status": r["status"], "state": r.get("state")} for r in original_warm["observations"]]
    ledger = {"runner": os.environ["GITHUB_SHA"], "run_id": os.environ["GITHUB_RUN_ID"],
              "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
              "pandapower": native.pp.__version__, "pandapower_rev": os.environ["PANDA_REV"],
              "matpower_rev": os.environ["MATPOWER_REV"],
              "octave":subprocess.check_output(["octave-cli","--version"],text=True).splitlines()[0],
              "inputs":{}, "attempts":[], "archived_warm":prior,
              "archive_sha256":sha((HERE.parent / "PowerGrid_RTS73_Redispatch_Cases.zip").read_bytes()),
              "prior_evidence_sha256":sha((HERE.parent / "evidence.json.gz").read_bytes())}
    for reverse in (0, 1):
        for cold in (0, 1):
            raw = loadmat(folder / f"in-{cold}-{reverse}.mat", simplify_cells=True)
            case, rows = canonical_case(raw["mpc"]), np.asarray(raw["order"], dtype=int)
            ledger["inputs"][f"{cold}-{reverse}"] = {"case": case, "source_rows": rows.tolist()}
            for limits in (0, 1):
                stem = folder / f"mp-{cold}-{reverse}-{limits}"
                for arm in ("matpower", "direct", "parallel"):
                    record = mp_run(stem, rows, case) if arm == "matpower" else pp_run(case, rows, limits, arm)
                    record.update(arm=arm, cold=cold, limits=limits, reverse=reverse)
                    ledger["attempts"].append(record)
    compressed = gzip.compress(encode(ledger), mtime=0)
    Path("cold_observations.json.gz").write_bytes(compressed)
    results = summarize(ledger)
    Path("cold_endpoints.json").write_text(json.dumps(results, indent=2, allow_nan=False)+"\n")
    print(json.dumps(results["counts"], sort_keys=True))
    # Portable receipt for workers that can read CI logs but not binary artifacts.
    b64 = base64.b64encode(compressed).decode()
    for pos in range(0, len(b64), 3000):
        print("COLD_BYTES", pos, b64[pos:pos+3000])


if __name__ == "__main__":
    main()
