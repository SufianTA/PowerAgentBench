"""Compare five-decimal reference angles with their declared tolerances on public cases."""

import copy
import hashlib
import importlib
import json
import os
from pathlib import Path

import numpy as np
import pandapower as pp
from pandapower.converter.pypower.from_ppc import from_ppc, validate_from_ppc
from pypower.ppoption import ppoption
from pypower.runpf import runpf


CASES = ("case9", "case14", "case30", "case57", "case118", "case300")
LIMITS = {"bus_vm_pu": 1e-6, "bus_va_degree": 1e-5,
          "branch_p_mw": None, "branch_q_mvar": None, "gen_p_mw": None, "gen_q_mvar": None}


def study(name):
    module = importlib.import_module("pypower." + name)
    src = getattr(module, name)()
    out = {"name": name, "buses": len(src["bus"]),
           "source_sha256": hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()}
    stage = "PYPOWER"
    try:
        ref, success = runpf(src, ppoption(VERBOSE=0, OUT_ALL=0, ENFORCE_Q_LIMS=False,
                                          PF_ALG=1, PF_TOL=1e-10, PF_MAX_IT=50))
        if not success:
            raise RuntimeError("PYPOWER failed to converge")
        stage = "conversion"
        net = from_ppc(copy.deepcopy(ref), f_hz=60, validate_conversion=False)
        stage = "pandapower"
        pp.runpp(net, init="flat", calculate_voltage_angles=True, max_iteration=50, trafo_model="pi",
                 enforce_q_lims=False, numba=False, lightsim2grid=False, tolerance_mva=1e-9)
        if not net.converged:
            raise RuntimeError("pandapower failed to converge")
        stage = "comparison"
        observed = net.res_bus.loc[ref["bus"][:, 0].astype(int), ["vm_pu", "va_degree"]].to_numpy()
        records = {}
        for variant in ("native_precision", "five_decimal_angles"):
            supplied = copy.deepcopy(ref)
            if variant == "five_decimal_angles":
                supplied["bus"][:, 8] = np.round(supplied["bus"][:, 8], decimals=5)
            mag, angle = map(float, np.max(np.abs(supplied["bus"][:, 7:9] - observed), axis=0))
            records[variant] = {"max_vm_delta_pu": mag, "max_angle_delta_deg": angle,
                "expected_accept": mag < LIMITS["bus_vm_pu"] and angle < LIMITS["bus_va_degree"],
                "native_accept": bool(validate_from_ppc(supplied, net, max_diff_values=LIMITS))}
        return dict(out, status="assessed", results=records)
    except Exception as e:
        return dict(out, status="unavailable", stage=stage, reason=f"{type(e).__name__}: {e}")


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm", choices=("released", "quantity"))
    args = p.parse_args()
    outcomes = [study(name) for name in CASES]
    payload = {"arm": args.arm, "runner": os.environ["GITHUB_SHA"], "run_id": os.environ["GITHUB_RUN_ID"],
               "cases": outcomes, "limits": LIMITS}
    Path("panel-" + args.arm + ".json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload))
    assessed = [case for case in outcomes if case["status"] == "assessed"]
    assert assessed, "No paired observations"
    for case in assessed:
        for record in case["results"].values():
            if args.arm == "quantity":
                assert record["expected_accept"] == record["native_accept"]
            else:
                prediction = max(record["max_vm_delta_pu"], record["max_angle_delta_deg"]) < min(
                    LIMITS["bus_vm_pu"], LIMITS["bus_va_degree"])
                assert prediction == record["native_accept"]
