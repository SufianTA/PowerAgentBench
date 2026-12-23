"""Verify representation-pair accounting, publish the per-family table and skipped reasons."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = json.loads((HERE / "permutation.json").read_text())
COHORT = json.loads((HERE / "cohort.json").read_text())
ARMS = ("matpower", "stock", "patched")
VR = ("original", "duplicate")
families = {}
for item in sorted(COHORT, key=lambda r: (r["buses"], r["path"])):
    chosen = item["family"] not in families
    assert chosen == item["selected"]
    if chosen:
        families[item["family"]] = item["path"]
cases = STUDY["cases"]
assert {x["path"] for x in cases} == set(families.values())
assert len(cases) == len(families)
for r in cases:
    for arm in ARMS:
        pair = r["invariance"][arm]
        assert bool(pair) == all(r[arm][v]["status"] == "assessed" for v in VR)
        if pair:
            assert pair["pass"] == (max(pair["max_vm_pu"], pair["max_terminal_pu"]) <= 1e-6)
    for variant in VR:
        for arm in ARMS[1:]:
            comp = r["versus_matpower"][arm][variant]
            assert bool(comp) == all(r[a][variant]["status"] == "assessed" for a in (arm, "matpower"))
confirmed = [r for r in cases if r["invariance"]["matpower"] and r["invariance"]["matpower"]["pass"] and
             r["invariance"]["stock"] and not r["invariance"]["stock"]["pass"]]
restored = [r for r in confirmed if r["invariance"]["patched"] and r["invariance"]["patched"]["pass"]]
complete = sum(all(r["invariance"][a] for a in ARMS) for r in cases)
total_ref = sum(r["matpower"]["original"]["status"] == "assessed" for r in cases)
eligible = sum("selected_bus" in r for r in cases)
lines = ["# Prospective generator representation replication", "",
         f"The registered rule selected {len(cases)} sources, one per family, from {len(COHORT)} typical-operations "
         f"PGLib sources with 2,001–4,500 buses. Native MATPOWER returned {total_ref} original solutions; "
         f"{eligible} sources admitted the prescribed insertion and {complete} had complete numerical pairs for every engine. "
         f"{len(confirmed)} networks exhibited the registered stock counterexample and {len(restored)} of those passed the patched-converter invariance endpoint.", "",
         "A counterexample requires MATPOWER to preserve the original voltages and terminal powers when an offline copy "
         "of one online PV generator is inserted before it, while the stock converter changes at least one quantity by "
         "more than 1e-6 pu. All online generator rows, network parameters and setpoints are identical across the two inputs.", "",
         "| Case | Source PV bus | MATPOWER pair | Upstream stock pair | Patched pair |",
         "|---|---:|---|---|---|"]
for r in cases:
    cell = []
    for a in ARMS:
        p = r["invariance"][a]
        cell.append(("Pass" if p["pass"] else "Fail") + f" ({p['max_vm_pu']:.5g}, {p['max_terminal_pu']:.5g})" if p else
                    r[a]["original"].get("reason") or r[a]["duplicate"].get("reason", "Not assessed"))
    lines.append("| " + " | ".join([r["path"], str(r.get("selected_bus", "—")), *cell]) + " |")
lines += ["", "Parentheses give maximum absolute voltage-magnitude and branch-terminal component changes, respectively, in pu. "
          "A failed or missing original reference ends that network's registered pair. The ledger retains each variant, "
          "the online source row, converted device roles, numerical endpoints and cross-engine differences.", "",
          "## Agreement with the native reference", "",
          "| Case | Stock, original | Stock, offline copy | Patched, original | Patched, offline copy |",
          "|---|---:|---:|---:|---:|"]
for r in cases:
    if r.get('selected_bus') is None:
        continue
    cells = []
    for a in ARMS[1:]:
        for v in VR:
            pair = r['versus_matpower'][a][v]
            cells.append(f\"{pair['max_terminal_pu']:.6g}\" if pair else 'Unavailable')
    lines.append('| ' + ' | '.join([r['path'], *cells]) + ' |')
lines += ["", "Entries are maximum absolute terminal-power component differences from MATPOWER in pu. "
          "On each observed network, the duplicate became an inactive regulating generator in stock and an inactive fixed-injection device after the patch. "
          "The original online row correspondingly became a fixed-injection device in stock and retained voltage control after the patch.", "",
          "[Preregistration](https://github.com/SufianTA/PowerAgentBench/commit/" + STUDY["preregistration"] +
          ") · [Frozen cohort](cohort.json) · [Run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51433955907) "
          "· [Measured ledger](permutation.json)"]
(HERE / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
