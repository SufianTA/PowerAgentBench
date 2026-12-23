"""A representation sensitivity for the all-zero nominal-kV sources in the first panel."""

import argparse
import copy
import importlib
import json
import os
from pathlib import Path

import numpy as np
import pandapower as pp
from pandapower.converter.pypower.from_ppc import from_ppc, validate_from_ppc
from pypower.ppoption import ppoption
from pypower.runpf import runpf
from precision_panel import LIMITS


def compare(name, arm):
    case = getattr(importlib.import_module("pypower." + name), name)()
    assert set(case["bus"][:, 9]) == {0.0}
    results = []
    source_states = []
    native_states = []
    for kv in (0, 110, 220):
        src = copy.deepcopy(case)
        src["bus"][:, 9] = kv
        solved, ok = runpf(src, ppoption(VERBOSE=0, OUT_ALL=0, PF_ALG=1,
                                         ENFORCE_Q_LIMS=False, PF_TOL=1e-10, PF_MAX_IT=50))
        assert ok
        source_states.append(np.r_[solved["bus"][:, 7:9].ravel(), solved["branch"][:, 13:17].ravel()])
        result = {"nominal_kv": kv}
        try:
            net = from_ppc(copy.deepcopy(solved), f_hz=60, validate_conversion=False)
            pp.runpp(net, init="flat", calculate_voltage_angles=True, max_iteration=50, trafo_model="pi",
                     enforce_q_lims=False, numba=False, lightsim2grid=False, tolerance_mva=1e-9)
            assert net.converged
            native = net.res_bus.loc[solved["bus"][:,0].astype(int), ["vm_pu", "va_degree"]].to_numpy()
            native_states.append(native.copy())
            records = {}
            for decimals in (None, 5):
                supplied = copy.deepcopy(solved)
                if decimals is not None:
                    supplied["bus"][:, 8] = np.round(supplied["bus"][:, 8], decimals)
                mag, angle = map(float, np.max(np.abs(supplied["bus"][:,7:9] - native), axis=0))
                accepted = bool(validate_from_ppc(supplied, net, max_diff_values=LIMITS))
                predicted = mag < 1e-6 and angle < 1e-5
                result_key = "unrounded" if decimals is None else "rounded"
                records[result_key] = {"max_vm_pu": mag, "max_va_deg": angle,
                                       "expected_accept": predicted, "native_accept": accepted}
                expected = predicted if arm == "quantity" else max(mag, angle) < 1e-6
                assert accepted == expected
            result.update(status="assessed", results=records)
        except (FloatingPointError, pp.LoadflowNotConverged, ValueError) as exc:
            result.update(status="unavailable", reason=f"{type(exc).__name__}: {exc}")
        results.append(result)
    assert all(np.array_equal(source_states[0], row) for row in source_states[1:])
    assert results[0]["status"] == "unavailable"
    comparative = None
    if len(native_states) == 2:
        gap = np.max(np.abs(native_states[0] - native_states[1]), axis=0)
        comparative = {"max_vm_difference_pu": float(gap[0]), "max_va_difference_deg": float(gap[1])}
    return {"name": name, "all_original_kv_zero": True,
            "matpower_format_pypower_reference_max_change_all_variant_vm_va_pq": 0.0,
            "native_bus_difference_110_to_220": comparative, "variants": results}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm", choices=("released", "quantity"))
    args = p.parse_args()
    records = {"arm": args.arm, "runner": os.environ["GITHUB_SHA"], "run_id": os.environ["GITHUB_RUN_ID"],
               "cases": [compare(name, args.arm) for name in ("case14", "case57")]}
    print(json.dumps(records))
    Path("nominal-" + args.arm + ".json").write_text(json.dumps(records,indent=2) + "\n")
