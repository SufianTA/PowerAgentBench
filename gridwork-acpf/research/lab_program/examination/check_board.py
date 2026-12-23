"""Exercise replay. Run with Python 3.10+ after writing the board prediction."""
import cmath
import json
import math
import sys
from pathlib import Path

PRODUCT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PRODUCT / "adapter_review"))
from review import methods

BASE = 100.0
VF, VT = 1 + 0j, 0.96 - 0.08j
Z = 0.04 + 0.12j
B = 0.08
TOL = 1e-6


def winding_powers(tap, charging):
    internal = VF / tap
    series = (internal - VT) / Z
    half = 0.5j * charging
    current_f = (series + half * internal) / tap
    current_t = -series + half * VT
    return (BASE * VF * current_f.conjugate(), BASE * VT * current_t.conjugate())


def stamp(tap, charging):
    series = 1 / Z
    diagonal = series + 0.5j * charging
    return (diagonal / tap**2, -series / tap, -series / tap, diagonal)


def exercise(tap):
    charged = winding_powers(tap, B)
    bare = winding_powers(tap, 0.0)
    ff, ft, tf, tt = stamp(tap, B)
    from_stamp = (BASE * VF * (ff * VF + ft * VT).conjugate(),
                  BASE * VT * (tf * VF + tt * VT).conjugate())
    bare_stamp = stamp(tap, 0.0)
    shunts = (B / (2 * tap**2), B / 2)
    moved = (bare_stamp[0] + 1j * shunts[0], bare_stamp[1],
             bare_stamp[2], bare_stamp[3] + 1j * shunts[1])
    assert max(abs(a - b) for a, b in zip(charged, from_stamp)) < 1e-10
    assert max(abs(a - b) for a, b in zip(moved, (ff, ft, tf, tt))) < 1e-12

    def pair(power):
        return [power.real, power.imag]

    # Manufacture exactly the specified phasors; the required load changes with the tap.
    load = -charged[1]
    source = {
        "baseMVA": BASE,
        "bus": [[11, 3, 0., 0., 0., 0., 1, 1., 0.],
                [22, 1, load.real, load.imag, 0., 0., 1, 1., 0.]],
        "gen": [[11, charged[0].real, charged[0].imag, 300., -300., 1., BASE, 1]],
        "branch": [[11, 22, Z.real, Z.imag, B, 0., 0., 0., tap, 0., 1]],
    }
    state = {"converged": True, "bus_ids": [11, 22], "vm_pu": [abs(VF), abs(VT)],
             "va_deg": [0., math.degrees(cmath.phase(VT))],
             "generation_by_bus_mva": [pair(charged[0]), [0., 0.]],
             "branch_from_mva": [pair(charged[0])], "branch_to_mva": [pair(charged[1])]}
    export = {**state, "branch_from_mva": [pair(bare[0])], "branch_to_mva": [pair(bare[1])]}
    row = {"case": source, "reference": state, "solution": export, "profile": "basic"}
    checks = methods(TOL)
    correct = checks["physics"]({**row, "solution": state})
    reported = {name: check(row) for name, check in checks.items()}
    decisions = {name: result["decision"] for name, result in reported.items()}
    assert correct["decision"] == "accepted"
    assert decisions == {"convergence": "accepted", "voltage": "accepted",
                         "physics_without_terminals": "accepted", "physics": "inconsistent"}
    q_errors = [(a-b).imag for a, b in zip(bare, charged)]
    witness = reported["physics"]["witness"]
    expected_end = "from" if q_errors[0] > q_errors[1] else "to"
    assert witness["location"] == "branch:1:" + expected_end
    assert math.isclose(witness["absolute_residual"], max(q_errors), abs_tol=1e-9)
    # This is naive externalization minus the source at the fixed from-bus phasor.
    naive_mismatch = BASE * VF * (1j * (B/2 - shunts[0]) * VF).conjugate()
    return {"tap": tap, "charged_ends_MW_MVAr": [pair(s) for s in charged],
            "series_only_ends_MW_MVAr": [pair(s) for s in bare],
            "series_report_minus_source_Q_MVAr": q_errors, "external_shunts_pu": list(shunts),
            "naive_minus_source_from_Q_MVAr": naive_mismatch.imag,
            "reference_decision": correct["decision"], "series_export_decisions": decisions,
            "first_source_witness": witness["location"]}


if __name__ == "__main__":
    print(json.dumps([exercise(tap) for tap in (1.0, 1.25)], indent=2, allow_nan=False))
