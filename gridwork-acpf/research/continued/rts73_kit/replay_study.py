"""Recompute the RTS-73 results from the portable study kit using Python 3.10+."""

import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "code"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def compare_receipt(actual, archived, path="receipt"):
    """Compare computed floats across interpreters, preserving every categorical decision."""
    if isinstance(archived, dict):
        require(isinstance(actual, dict) and actual.keys() == archived.keys(), f"Fields differ at {path}")
        for k in archived:
            compare_receipt(actual[k], archived[k], f"{path}.{k}")
    elif isinstance(archived, list):
        require(isinstance(actual, list) and len(actual) == len(archived), f"Length differs at {path}")
        for i, (x, y) in enumerate(zip(actual, archived, strict=True)):
            compare_receipt(x, y, f"{path}[{i}]")
    elif type(archived) is float:
        require(type(actual) in (int, float) and math.isclose(actual, archived, rel_tol=2e-14, abs_tol=2e-12),
                f"Numerical receipt changed at {path}: {actual!r} vs {archived!r}")
    else:
        require(type(actual) is type(archived) and actual == archived, f"Receipt changed at {path}")


def check_manifest():
    manifest = json.loads((ROOT / "manifest.json").read_bytes())
    for name, digest in manifest.items():
        path = ROOT / name
        require(hashlib.sha256(path.read_bytes()).hexdigest() == digest,
                f"File differs from the kit manifest: {name}")


def check_original(source, evidence):
    from screen import literal_case
    from verify_case_archive import read_matrix

    model = literal_case(source)
    require(float(model["baseMVA"]) == evidence["original"]["baseMVA"], "Original base MVA changed")
    for name in ("bus", "gen", "branch", "gencost"):
        require(read_matrix(source.decode("utf-8"), name) == evidence["original"][name],
                f"Native source and literal {name} matrix disagree")


def replay():
    require(__debug__, "Run with ordinary Python so all scientific assertions execute")
    check_manifest()
    from screen import screen
    from verify import summarize
    from verify_case_archive import verify_case_archive
    from allocation_analysis import analyze
    from cold_analysis import summarize as cold_summary

    cases = ROOT / "cases"
    source = (cases / "pglib_opf_case73_ieee_rts.m").read_bytes()
    evidence = json.loads(gzip.decompress((ROOT / "records/evidence.json.gz").read_bytes()))
    expected = json.loads((ROOT / "records/endpoints.json").read_bytes())
    budget = screen(source)
    require(budget["source_sha256"] == evidence["source_sha256"], "Original source does not match study")
    require(budget == json.loads((ROOT / "records/case73.json").read_bytes()), "Original screen changed")
    results = summarize(evidence)
    compare_receipt(results, expected, "warm")
    require(results["checks"]["passes"], "AC feasibility check failed")
    check_original(source, evidence)
    verify_case_archive(cases, evidence)
    for reverse in (False, True):
        name = "rts73_redispatched" + ("_reverse" if reverse else "") + ".m"
        derived = (cases / name).read_bytes()
        require(hashlib.sha256(derived).hexdigest() == evidence["derived_input_hashes"][name],
                f"Solver input identity mismatch: {name}")
        db = screen(derived)
        require(db["all_reference_flexible"]["verdict"] == "inconclusive",
                "Contradiction between the redispatch witness and necessary active-power screen")
    runs = [x for x in results["comparisons"] if x["kind"] == "vs_acopf"]
    require(len(runs) == 12 and all(x["electrical_agreement"] for x in runs), "PF witness comparison changed")
    records = ROOT / "records"
    # The original allocation program binds itself to an exact recomputation
    # by the current interpreter. Above, that result was separately compared
    # field by field with the archived endpoint file.
    with TemporaryDirectory() as temporary:
        endpoint_file = Path(temporary) / "local_endpoints.json"
        endpoint_file.write_text(json.dumps(results, allow_nan=False), encoding="utf-8")
        allocation = analyze(records / "evidence.json.gz", endpoint_file)
    compare_receipt(allocation, json.loads((records / "allocation.json").read_bytes()), "allocation")
    cold_evidence = json.loads(gzip.decompress((records / "cold_observations.json.gz").read_bytes()))
    cold = cold_summary(cold_evidence)
    compare_receipt(cold, json.loads((records / "cold_endpoints.json").read_bytes()), "cold")
    cold_pairs = [r for r in cold["comparisons"] if r["cold"] and r["kind"] == "vs_warm"]
    require(len(cold_pairs) == 12 and all(r["electrical_agreement"] for r in cold_pairs),
            "Cold and warm electrical comparisons changed")
    require(cold["counts"]["initial_matches"] == 24, "Observed Newton starts changed")
    machine = allocation["native_pf"]["limits-0_reverse-0"]
    return {
        "original_demand_mw": float(budget["signed_demand_mw"]),
        "minimum_original_shortfall_mw": float(budget["all_reference_flexible"]["minimum_shortage_mw"]),
        "redispatched_generation_mw": results["redispatch"]["opf_total_pg_mw"],
        "maximum_nodal_p_residual_pu": results["checks"]["maxima"]["bus_balance_p_pu"],
        "maximum_nodal_q_residual_pu": results["checks"]["maxima"]["bus_balance_q_pu"],
        "warm_start_electrical_matches": len(runs),
        "cold_start_electrical_matches": len(cold_pairs),
        "observed_newton_starts": cold["counts"]["initial_matches"],
        "largest_unit_q_difference_mvar": machine["max_abs_unit_gap_mvar"],
        "largest_unit_q_difference_bus": machine["peak_bus"],
        "largest_unit_q_difference_source_row": machine["peak_source_row"],
        "checked_derived_inputs": 2,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Emit the numerical summary as JSON")
    args = parser.parse_args()
    try:
        outcome = replay()
    except (OSError, ValueError, KeyError, AssertionError) as exc:
        raise SystemExit(f"RTS-73 verification failed: {exc}") from exc
    if args.json:
        print(json.dumps(outcome, indent=2, allow_nan=False))
    else:
        print(f"Original fixed schedule: minimum {outcome['minimum_original_shortfall_mw']:,.1f} MW shortage.")
        print(f"Redispatched generation: {outcome['redispatched_generation_mw']:,.6f} MW.")
        print(f"Maximum AC nodal error: {outcome['maximum_nodal_q_residual_pu']:.3g} pu reactive, "
              f"{outcome['maximum_nodal_p_residual_pu']:.3g} pu active.")
        print("Two serialized cases verified against the original loads, network, limits, cost rows and witness.")
        print("All 12 warm-start electrical comparisons reproduced from archived native results.")
        print("All 12 cold-start electrical results match the warm controls; all 24 Newton starts verified.")
        print(f"Largest native OPF/PF machine difference: {outcome['largest_unit_q_difference_mvar']} MVAr, "
              f"bus {outcome['largest_unit_q_difference_bus']}, source row {outcome['largest_unit_q_difference_source_row']}.")
