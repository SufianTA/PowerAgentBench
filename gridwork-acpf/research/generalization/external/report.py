"""Validate the frozen denominator and regenerate the report and case-level CSV."""
import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = ("matpower", "stock", "candidate")
TOL = 1e-6


def is_external(case):
    return (case["stratum"] == "external" and case.get("previous_topology_matches") == []
            and case["source_status"] == "loaded")


def category(case):
    results = [case["arms"][k].get("source_pass") for k in ("stock", "candidate")]
    if None in results:
        return "unavailable"
    return {(False, True): "repaired", (True, False): "regressed", (True, True): "both_pass",
            (False, False): "both_fail"}[tuple(results)]


def tally(cases):
    return Counter(category(case) for case in cases)


def validate(ledger):
    cohort = json.loads((HERE / "cohort.json").read_text())
    assert len(cohort) == len(ledger["cases"]) == 26
    assert [c["case"] for c in cohort] == [c["case"] for c in ledger["cases"]]
    assert [c["blob"] for c in cohort] == [c["blob"] for c in ledger["cases"]]
    assert len({c["source_sha256"] for c in ledger["cases"]}) == 26
    assert ledger["versions"]["pandapower"] == "3.5.6"
    for c in ledger["cases"]:
        assert set(c["arms"]) == set(ARMS)
        for name in ARMS:
            arm = c["arms"][name]
            if arm["status"] == "assessed":
                assert arm["native_converged"] and math.isfinite(arm["max_source_pu"])
                assert arm["source_pass"] == (arm["max_source_pu"] <= TOL)
            else:
                assert arm["status"] == "unavailable" and arm["reason"]
            if name != "matpower":
                pair = c["comparisons"][name]
                expected = all(c["arms"][k]["status"] == "assessed" for k in (name, "matpower"))
                assert bool(pair) == expected
                if pair:
                    assert pair["pass"] == (max(pair["max_vm_pu"], pair["max_terminal_pu"]) <= TOL)


def field(result, name):
    value = result.get(name)
    if value is None:
        return ""
    return f"{value:.12g}" if type(value) is float else value


def write_csv(cases, path):
    rows = []
    for c in cases:
        row = {k: c.get(k) for k in ("case", "buses", "branches", "generators", "stratum", "lineage", "blob",
                                       "source_sha256", "topology_sha256", "targeted_rows", "reversed_rows",
                                       "charged_rows", "affected_rows")}
        row["previous_topology_matches"] = ",".join(c.get("previous_topology_matches", []))
        row["paired_result"] = category(c)
        for name, arm in c["arms"].items():
            for k in ("native_converged", "status", "source_pass", "max_source_pu", "audit", "stage", "reason"):
                row[name + "_" + k] = field(arm, k)
        for name, pair in c["comparisons"].items():
            for k in ("pass", "max_vm_pu", "max_terminal_pu"):
                row[name + "_vs_matpower_" + k] = field(pair or {}, k)
        rows.append(row)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def make_report(ledger, run_url):
    cases = ledger["cases"]
    external = [c for c in cases if is_external(c)]
    affected = [c for c in cases if c.get("affected_rows", 0) > 0]
    related = [c for c in cases if c["stratum"] == "known_or_related"]
    ext_affected = [c for c in affected if is_external(c)]
    controls = [c for c in cases if c.get("affected_rows") == 0]
    lines = ["# PGLib external transformer panel", "",
             "The frozen comparison covers all 26 typical-operations PGLib-OPF v23.07 source files through "
             "2,000 buses. Each native engine attempted one fixed-dispatch Newton power flow per source. "
             "A source-terminal pass requires every active/reactive terminal component to agree with "
             "the original branch equations at the returned voltages within 1e-6 pu.", "",
             "## Paired source-terminal results", "",
             "| Source cases | Registered | Both assessed | Both pass | Stock fail → metered pass | Stock pass → metered fail | Both fail | Unavailable pair |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    groups = [("All sources", cases), ("Known or related benchmarks", related),
              ("External, no prior labeled topology match", external), ("All with changed transformer plans", affected),
              ("External with changed plans", ext_affected), ("All unchanged controls", controls)]
    for name, subset in groups:
        t = tally(subset)
        lines.append(f"| {name} | {len(subset)} | {len(subset)-t['unavailable']} | {t['both_pass']} | {t['repaired']} | {t['regressed']} | {t['both_fail']} | {t['unavailable']} |")
    lines.extend(["", "All attempted cases remain in the registered column. Each source file contributes once "
                  "to a paired category. Related topologies and shared source families limit statistical independence. "
                  "The affected set is the union of transformer rows reoriented or assigned charging meters.",
                  "", "## Independent-reference agreement", "",
                  "| Arm and scope | Cases | Source terminals assessed | Own-state terminal pass | MATPOWER comparisons | Voltage and terminal agreement | Basic audit accepted |",
                  "|---|---:|---:|---:|---:|---:|---:|"])
    for group, subset in (("all", cases), ("external", external), ("external affected", ext_affected)):
        for arm in ARMS:
            a = [c["arms"][arm] for c in subset]
            comparisons = [c["comparisons"].get(arm) for c in subset]
            count = sum(x is not None for x in comparisons)
            passed = sum(1 for x in comparisons if x and x["pass"])
            col = f"{count} | {passed}" if arm != "matpower" else "— | —"
            lines.append(f"| {arm}, {group} | {len(subset)} | {sum(x['status']=='assessed' for x in a)} | {sum(x.get('source_pass') is True for x in a)} | {col} | {sum(x.get('audit')=='accepted' for x in a)} |")
    lines.extend(["", "Reference agreement requires both maximum voltage-magnitude and branch-terminal component differences "
                  "at or below 1e-6 pu. The source audit also tests bus-level physical consistency. A missing native solution "
                  "or unavailable terminal vector leaves a pair unassessed.", "", "## External families", "",
                  "| Conservative family | Sources | Affected | Paired affected | Repaired | Regressed | All-case paired coverage |",
                  "|---|---|---:|---:|---:|---:|---|"])
    families = defaultdict(list)
    for c in external:
        families[c["lineage"]].append(c)
    for name, subset in sorted(families.items()):
        act = [c for c in subset if c.get("affected_rows", 0) > 0]
        t = tally(act)
        paired = sum(category(c) != "unavailable" for c in subset)
        label = f"{paired}/{len(subset)}"
        names = ", ".join(c["case"].removeprefix("pglib_opf_case") for c in subset)
        lines.append(f"| {name} | {names} | {len(act)} | {len(act)-t['unavailable']} | {t['repaired']} | {t['regressed']} | {label} |")
    witnessed = sum(bool(tally([c for c in subset if c.get('affected_rows', 0) > 0])['repaired']) and
                    not tally([c for c in subset if c.get('affected_rows', 0) > 0])['regressed']
                    for subset in families.values())
    lines.extend(["", f"{witnessed} of the {len(families)} registered external families witnessed a repair under the predefined rule. "
                  "The following cases are the entire external subset with paired observations. Both SDET-derived cases "
                  "retain a substantial difference from the native MATPOWER state after passing the terminal equation check.", "",
                  "| External case | Changed rows | Stock own-state error (pu) | Metered own-state error (pu) | Metered vs MATPOWER max voltage difference (pu) | Metered vs MATPOWER max terminal difference (pu) | Metered basic audit |",
                  "|---|---:|---:|---:|---:|---:|---|"])
    for c in external:
        pair = c['comparisons']['candidate']
        if category(c) == 'unavailable' or not pair:
            continue
        stock, candidate = (c['arms'][a] for a in ('stock', 'candidate'))
        lines.append(f"| {c['case'].removeprefix('pglib_opf_case')} | {c['affected_rows']} | "
                     f"{stock['max_source_pu']:.5g} | {candidate['max_source_pu']:.5g} | "
                     f"{pair['max_vm_pu']:.5g} | {pair['max_terminal_pu']:.5g} | {candidate['audit']} |")
    causes = Counter((name, c["arms"][name]["stage"], c["arms"][name]["reason"])
                     for c in cases for name in ARMS if c["arms"][name]["status"] != "assessed")
    if causes:
        lines.extend(["", "## Missing outcomes", "", "| Arm | Stage | Cases | Native or measurement reason |",
                      "|---|---|---:|---|"])
        for (name, stage, reason), n in sorted(causes.items()):
            lines.append(f"| {name} | {stage} | {n} | {reason.replace('|', '/').replace(chr(10), ' ')} |")
    nmatch = sum(bool(c.get("previous_topology_matches")) for c in cases)
    wiring = defaultdict(list)
    for case in cases:
        if case.get("topology_sha256"):
            wiring[case["topology_sha256"]].append(case["case"].removeprefix("pglib_opf_case"))
    duplicates = [", ".join(members) for members in wiring.values() if len(members) > 1]
    topology_note = ("Repeated labeled topology within PGLib: " + "; ".join(duplicates) + ". "
                     if duplicates else "Every loaded PGLib source had distinct labeled topology. ")
    lines.extend(["", "## Source overlap and reproduction", "",
                  f"The panel compared labeled branch topology against {ledger['prior_models_fingerprinted']} historical "
                  f"MATPOWER models through 2,000 buses. {nmatch} of the 26 cases matched one or more. "
                  + topology_note + "The source ledger lists every match, pin and per-case maximum. "
                  "A differently labeled relative could evade this topology screen. PGLib cases were developed for OPF. "
                  "The study compares power-flow implementations at their published dispatch, which may fail to converge.",
                  "", "Read the [preregistration](https://github.com/SufianTA/PowerAgentBench/commit/" + ledger["freeze_commit"] +
                  "), [native execution](" + run_url + "), [case table](cases.csv) and [machine-readable ledger](ledger.json).",
                  "", "To reproduce, run the external-panel workflow on its measured revision or reproduce the checkout pins, "
                  "environment and commands in [.github/workflows/gridwork-external-panel.yml](../../../../.github/workflows/gridwork-external-panel.yml). "
                  "Regenerate these tables with `python report.py ledger.json --run-url <workflow-run-url>`."])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--run-url", required=True)
    args = parser.parse_args()
    ledger = json.loads(args.ledger.read_text())
    validate(ledger)
    write_csv(ledger["cases"], args.ledger.parent / "cases.csv")
    (args.ledger.parent / "RESULTS.md").write_text(make_report(ledger, args.run_url), encoding="utf-8")
