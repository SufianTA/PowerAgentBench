"""Cross-check the matched pair and a linear false positive with upstream PYPOWER and Gridwork."""
import json
from pathlib import Path
import sys

import numpy as np
from pypower.api import ppoption, runpf
from three_bus import admissible_solutions, boundaries, matpower_case, solve as fixed_case

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from solver import solve as gridwork
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from risk import screen


def pypower_fixed(case, a, b, mask):
    """Apply externally specified generator modes before using upstream runpf."""
    ppc = {k: np.asarray(v, dtype=float) if k in ("bus", "gen", "branch") else v
           for k, v in case.items()}
    for i, (regulates, injection) in enumerate(zip(mask, (-a, b)), start=1):
        if not regulates:
            ppc["bus"][i, 1] = 1
            ppc["gen"][i, 2] = ppc["bus"][i, 3] + ppc["baseMVA"] * injection
    rows, success = runpf(ppc, ppoption(VERBOSE=0, OUT_ALL=0, PF_TOL=1e-11))
    if not success:
        raise ArithmeticError("upstream PYPOWER did not converge")
    return rows["bus"][1:, 7]


def main():
    linear, exact = boundaries(10, 4, .1)
    tests = ((4, .25), (20, .25), (4, (linear + exact) / 2), (4, .357))
    comparison = []
    for c, b in tests:
        h = d = 10
        a = .1
        accepted = admissible_solutions(h, d, c, a, b)[0]
        case = matpower_case(h, d, c, a, b)
        basic = gridwork(case, tolerance=1e-10)
        prediction = screen(case, basic)
        det = h * d + h * c + d * c
        tangent_vm = np.array([(-(d + c) * a + c * b) / det, (-c * a + (h + c) * b) / det])
        expected_flags = [bus for bus, wrong in zip((2, 3), (tangent_vm[0], -tangent_vm[1]))
                          if wrong > 1e-4]
        predicted_vm = {row["bus"]: row["delta_vm_pu"] for row in prediction["initial"]}
        if prediction["predicted_buses"] != expected_flags or set(predicted_vm) != {2, 3}:
            raise ArithmeticError("Gridwork screen disagrees with analytical tangent bus identities")
        result = gridwork(case, tolerance=1e-10, enforce_q_limits=True)
        if not result["converged"]:
            raise ArithmeticError("Gridwork did not converge")
        freeze_expected = np.asarray(fixed_case(h, d, c, a, b)[:2])
        accepted_expected = np.asarray(accepted[2:4])
        errors = {
            "pypower_frozen_vm_error": float(max(abs(pypower_fixed(case, a, b, (False, False)) - freeze_expected))),
            "pypower_admissible_vm_error": float(max(abs(pypower_fixed(case, a, b, accepted[:2]) - accepted_expected))),
            "gridwork_vm_error": float(max(abs(np.asarray(result["vm_pu"][1:]) - accepted_expected))),
            "gridwork_tangent_vm_error": float(max(abs(np.array([predicted_vm[2], predicted_vm[3]]) - tangent_vm))),
        }
        if max(errors.values()) >= 1e-9:
            raise ArithmeticError(f"independent AC voltage comparisons failed: {errors}")
        comparison.append(dict(h=h, d=d, a=a, c=c, b=b, a_regulates=accepted[0],
                               gridwork_limited_buses=result["reactive_limited_bus_ids"],
                               guarded_screen_buses=prediction["predicted_buses"],
                               tangent_delta_vm_a=float(tangent_vm[0]),
                               frozen_delta_vm_a=float(freeze_expected[0] - 1.0), **errors))
    print(json.dumps(comparison, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
