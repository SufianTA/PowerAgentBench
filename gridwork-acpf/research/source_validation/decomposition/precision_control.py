"""Replay a measured export-precision control on the frozen French nominal basic state."""
import argparse
import copy
import hashlib
import json
import statistics
from pathlib import Path
from zipfile import ZipFile

from decompose import decompose
from precision import precision_review


ARCHIVE_SHA = "f1900c0904185144b3d715b8a7fa7474a25e7d043ef95175cc51968722badaac"
CASE_SHA = "287b1ea7eada6c766e866156d32f948b78b272462408f105c6da6a541365631a"
STATE_SHA = "e106abd4260e67e36ee965f2419cb83dba094656adf336efe32f010850e33443"
STEPS = dict(vm_step_pu=1e-6, va_step_deg=.001, p_step_mw=0., q_step_mvar=0.)


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def run(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise ValueError("Expected the pinned states-case2848rte-100.zip")
    with ZipFile(archive) as z:
        case = json.loads(z.read("basic/input.json"))
        original = json.loads(z.read("basic/matpower.state.json"))
    if (digest(case), digest(original)) != (CASE_SHA, STATE_SHA):
        raise ValueError("Frozen case or state digest differs")
    rounded = {**original, "vm_pu": [round(v, 6) for v in original["vm_pu"]],
               "va_deg": [round(v, 3) for v in original["va_deg"]]}
    gap = decompose(case, original, rounded)
    base = precision_review(case, original, 0, 0, 0, 0)
    trial = precision_review(case, rounded, **STEPS, rows=True)
    rows = trial.pop("component_rows")
    efficiencies = {}
    for unit in ("MW", "MVAr"):
        subset = [r for r in rows if r["unit"] == unit]
        signal = [r for r in subset if abs(r["residual"]) > .001]
        efficiencies[unit] = {
            "components_inside_rounding_envelope_plus_numeric_allowance_at_zero_tolerance":
                sum(r["abs_residual_lower_bound"] == 0. for r in subset),
            "components_with_abs_residual_over_0p001": len(signal),
            "median_envelope_to_abs_residual_among_over_0p001":
                statistics.median(r["rounding_envelope"] / abs(r["residual"]) for r in signal),
            "maximum_abs_residual_to_envelope": max(abs(r["residual"]) / r["rounding_envelope"]
                                                     for r in subset if r["rounding_envelope"] > 0.)}
    # Fixed first branch, from-end MW. Add one known reporting offset after voltage rounding.
    altered = copy.deepcopy(rounded)
    altered["branch_from_mva"][0][0] += 2.5
    positive = precision_review(case, altered, **STEPS, rows=True)
    offset = [r for r in positive.pop("component_rows") if r["classification"] == "resolved_above_threshold"]
    if len(offset) != 1 or (offset[0]["row"], offset[0]["side"], offset[0]["unit"]) != (1, "from", "MW"):
        raise AssertionError("The planted offset did not resolve uniquely")
    if any(r["abs_residual_lower_bound"] > 0 for r in rows):
        raise AssertionError("Declared bounds missed a rounded-only component")
    return {"schema": "powergrid.terminal-precision-control.v1", "study": "case2848rte nominal basic MATPOWER",
            "source_archive_sha256": ARCHIVE_SHA, "canonical_case_sha256": CASE_SHA,
            "original_state_sha256": STATE_SHA, "rounded_state_sha256": digest(rounded),
            "offset_state_sha256": digest(altered), "branches": len(case["branch"]),
            "components": len(rows), "unmodified_control": base,
            "voltage_rounding_only": {"pair_vs_original_max_abs": gap["max_abs"], "precision": trial,
                                      "observed_envelope_looseness": efficiencies,
                                      "peak_absolute_residual": max(rows, key=lambda r: abs(r["residual"]))},
            "known_2p5_MW_offset_after_rounding": {"precision": positive, "resolved_components": offset}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = json.dumps(run(args.archive), indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
