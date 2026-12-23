"""Re-solve manufactured nominal and rescaled grids with PYPOWER from fresh guesses."""

import argparse
import importlib.metadata
import json
from pathlib import Path

import numpy as np
from pypower.ppoption import ppoption
from pypower.runpf import runpf

from challenge import revision


def verify(case_id, guess):
    req = revision(case_id)
    oracle = req["solution"]
    case = req["case"]
    for name in ("bus", "gen", "branch"):
        case[name] = np.array(case[name], dtype=float)
    bus = case["bus"]
    # Only the reference retains its phase; all nonreference phasors get new guesses.
    bus[1, 8], bus[2, 8], bus[2, 7] = guess
    output, ok = runpf(case, ppoption(VERBOSE=0, OUT_ALL=0, PF_TOL=1e-12, PF_MAX_IT=40))
    if not ok:
        raise RuntimeError("PYPOWER failed to converge")
    rows = {int(row[0]): row for row in output["bus"]}
    generation = {}
    for unit in output["gen"]:
        if unit[7] > 0:
            bus_id = int(unit[0])
            generation[bus_id] = generation.get(bus_id, 0j) + complex(*unit[1:3])
    dv, da, ds = [], [], []
    for i, bus_id in enumerate(oracle["bus_ids"]):
        if oracle["vm_pu"][i] is not None:
            dv.append(abs(rows[bus_id][7] - oracle["vm_pu"][i]))
            da.append(abs((rows[bus_id][8] - oracle["va_deg"][i] + 180) % 360 - 180))
        ds.append(abs(generation.get(bus_id, 0j) - complex(*oracle["generation_by_bus_mva"][i])))
    branch_error = []
    for i, br in enumerate(output["branch"]):
        for j, name in [(13, "branch_from_mva"), (15, "branch_to_mva")]:
            branch_error.append(abs(complex(*br[j:j + 2]) - complex(*oracle[name][i])))
    maxima = {"magnitude_pu": max(dv), "angle_deg": max(da),
              "generation_mva": max(ds), "terminal_power_mva": max(branch_error)}
    return {"case": case_id, "initial_pv_angle_deg_pq_angle_deg_pq_vm_pu": guess,
            "max_abs_error": maxima, "passed": maxima["magnitude_pu"] < 1e-9 and
            maxima["angle_deg"] < 1e-8 and max(maxima["generation_mva"],
                                               maxima["terminal_power_mva"]) < 1e-7}


if __name__ == "__main__":
    p = argparse.ArgumentParser(__doc__)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    rows = [verify(case_id, guess) for case_id in ["A01", "A04"]
            for guess in [[0, 0, 1.0], [-7, -15, .92]]]
    report = {"oracle": "PYPOWER Newton AC power flow, fixed-voltage PV and unconstrained slack",
              "pypower": importlib.metadata.version("pypower"),
              "numpy": importlib.metadata.version("numpy"), "scipy": importlib.metadata.version("scipy"),
              "scope": "A01 and A04 have interior PV reactive dispatch. This check exercises "
                       "phasors, summed online generation and all original branch terminals.",
              "rows": rows}
    text = json.dumps(report, sort_keys=True, indent=2, allow_nan=False)
    print(text)
    args.out.write_text(text + "\n")
    raise SystemExit(0 if all(row["passed"] for row in rows) else 1)
