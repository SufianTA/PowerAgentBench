"""Recompute the RTS-73 results from the portable study kit using Python 3.10+."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "code"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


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
    from screen import screen
    from verify import summarize
    from verify_case_archive import verify_case_archive

    check_manifest()
    cases = ROOT / "cases"
    source = (cases / "pglib_opf_case73_ieee_rts.m").read_bytes()
    evidence = json.loads(gzip.decompress((ROOT / "records/evidence.json.gz").read_bytes()))
    expected = json.loads((ROOT / "records/endpoints.json").read_bytes())
    budget = screen(source)
    require(budget["source_sha256"] == evidence["source_sha256"], "Original source does not match study")
    require(budget == json.loads((ROOT / "records/case73.json").read_bytes()), "Original screen changed")
    results = summarize(evidence)
    require(results == expected and results["checks"]["passes"], "Witness or registered endpoints changed")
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
    return {
        "original_demand_mw": float(budget["signed_demand_mw"]),
        "minimum_original_shortfall_mw": float(budget["all_reference_flexible"]["minimum_shortage_mw"]),
        "redispatched_generation_mw": results["redispatch"]["opf_total_pg_mw"],
        "maximum_nodal_p_residual_pu": results["checks"]["maxima"]["bus_balance_p_pu"],
        "maximum_nodal_q_residual_pu": results["checks"]["maxima"]["bus_balance_q_pu"],
        "warm_start_electrical_matches": len(runs),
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
