"""Apply the local PV audit to a published PowerArena result."""
import argparse
import json
from pathlib import Path
import sys

from check import ROOT, audit_state, finite
sys.path.insert(0, str(ROOT / "arena"))
from identity import branch_ids, generator_ids
from replay import CASES, SITE, by_bus, fetch_bundle, read_case


def calculate(name, engine, profile):
    case, source = read_case(name)
    run = f"{name}.{engine}.pf-{profile}-v1"
    url = f"{SITE}/files/{run}/"
    summary, tables, _, hashes = fetch_bundle(url, name, "pf-" + profile + "-v1")
    if summary["run_id"] != run:
        raise ValueError("Published run identifier differs from the request")
    bus_rows, branch_rows = tables["bus"], tables["branch"]
    energized = {str(int(b[0])) for b in case["bus"] if b[1] != 4}
    if set(bus_rows) != energized:
        raise ValueError("Published voltage rows do not cover exactly the energized buses")
    gen_map = {uid: {"bus": int(case["gen"][i][0]), "online": case["gen"][i][7] > 0}
               for i, uid in generator_ids(case).items()}
    totals = by_bus(tables["gen"], gen_map)
    offline_outputs = {}
    for uid, g in gen_map.items():
        row = tables["gen"][uid]
        pair = [finite(row["p_mw"]), finite(row["q_mvar"])]
        if not g["online"] and max(map(abs, pair))/case["baseMVA"] > 1e-6:
            offline_outputs[uid] = pair
    ids = branch_ids(name, case["branch"])
    live = {ids[i] for i, row in enumerate(case["branch"]) if row[10] > 0}
    if set(branch_rows) != live:
        raise ValueError("Published branch rows do not cover exactly the in-service circuits")
    result = {"converged": True, "bus_ids": [], "vm_pu": [], "va_deg": [],
              "generation_by_bus_mva": [], "branch_from_mva": [], "branch_to_mva": []}
    for b in case["bus"]:
        n = str(int(b[0]))
        result["bus_ids"].append(int(n))
        row = bus_rows.get(n, {})
        for k in ("vm_pu", "va_deg"):
            result[k].append(row.get(k))
        gen = totals.get(n, {})
        result["generation_by_bus_mva"].append([gen.get("p_mw", 0), gen.get("q_mvar", 0)])
    for i in range(len(case["branch"])):
        row = branch_rows.get(ids[i], {})
        for end in ("from", "to"):
            result["branch_" + end + "_mva"].append([row.get("p_" + end + "_mw", 0),
                                                      row.get("q_" + end + "_mvar", 0)])
    report = audit_state(case, result, profile)
    if offline_outputs and report["decision"] != "indeterminate":
        report["decision"] = "inconsistent"
        report["failing_checks"].append("offline_unit_output")
        report["offline_unit_output"] = offline_outputs
    report.update(run_id=run, published_url=url, files_sha256=hashes,
                  source_sha256=source["sha256"], source_url=source["url"])
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("case", choices=CASES)
    ap.add_argument("solver")
    ap.add_argument("--profile", choices=("qlim", "basic"), default="qlim")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    try:
        if not args.solver or not all(c.isalnum() or c in "-_" for c in args.solver):
            raise ValueError("Invalid solver ID")
        report = calculate(args.case, args.solver, args.profile)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        report = {"decision": "indeterminate", "reason": str(exc)}
    text = json.dumps(report, indent=2, allow_nan=False)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    sys.exit({"accepted": 0, "inconsistent": 2, "indeterminate": 3}[report["decision"]])
