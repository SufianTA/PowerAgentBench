# Why the native engines disagreed on case1888rte

Two online generators lost voltage control during import into pandapower 3.5.6. Moving the online unit ahead of the offline units at each of PV buses 817 and 973 reduced the largest terminal reactive-power difference from 4.691461 MVAr to 9.82 × 10⁻¹⁰ MVAr. The same row permutations changed none of the measured MATPOWER outputs. The shipped solver archive stayed unchanged throughout.

## Intervention results

Each row compares two native Newton solves from the source voltage state. Power limits on generators were unenforced. The terminal column covers all 2,531 branches at both ends. The voltage column covers all 1,888 buses. The dataset contains 298 original generator records. Values are maximum absolute cross-engine differences.

| Copy supplied to both engines | Terminal Q (MVAr) | Voltage magnitude (pu) | MATPOWER / candidate full decision on the copy |
|---|---:|---:|---|
| Original | 4.691461 | 0.001095825 | Indeterminate / indeterminate |
| Relabel all four orphan PV buses as PQ | 4.691461 | 0.001095825 | Accepted / inconsistent |
| Use common generator voltage targets | 4.691461 | 0.001095825 | Indeterminate / indeterminate |
| Swap online unit to first slot only at 817 | 0.7181315 | 0.0010959 | Indeterminate / indeterminate |
| Swap online unit to first slot only at 973 | 4.691461 | 0.00026085 | Indeterminate / indeterminate |
| Make both swaps | 9.82 × 10⁻¹⁰ | 4.44 × 10⁻¹³ | Indeterminate / indeterminate |
| Both swaps, orphan PV→PQ, common generator targets | 9.82 × 10⁻¹⁰ | 4.44 × 10⁻¹³ | Accepted / accepted |
| Reorder two generators on distinct single-unit buses | 4.691461 | 0.001095825 | Indeterminate / indeterminate |

The worst original terminal difference was at the from end of source branch row 1415. The worst voltage difference was at bus 973. With both swaps, the remaining largest differences were 9.12 × 10⁻¹² degrees in reference-aligned angle, 6.89 × 10⁻¹⁰ MW in bus generation and 5.68 × 10⁻¹⁰ MVAr in bus generation. The largest active-power terminal difference was 3.62 × 10⁻¹⁰ MW.

## Native role assignment

The converter chooses a representative generator by its position within the bus group, then sets each native element's in-service flag. On both original PV buses, the first record was offline. The online unit entered the native model as an `sgen`, which supplies fixed P and Q. Swapping complete records moved the regulating role to the available unit. Both target voltages were 1.039 pu.

| Bus | Original candidate VM (pu) | Original candidate Q (MVAr) | Candidate VM after both swaps (pu) | Candidate Q after both swaps (MVAr) |
|---|---:|---:|---:|---:|
| 817 | 1.03926085 | 0.90000 | 1.03900000 | −3.79073 |
| 973 | 1.04009583 | −10.00000 | 1.03900000 | −10.69368 |

All generator records retain their original dispatch, limits, status and voltage targets in these two swaps. The lookup and reported Q changed exactly at the affected roles. Changing only an unused rating or reordering units on distinct buses preserved all measured outputs. The registered offline swap at 817 exchanges two numerically identical records and is an exact-input duplicate. The distinct-bus sham changes two numerical rows and provides a separate order control. [pandapower 3.5.6 importer](https://github.com/e2nIEE/pandapower/blob/v3.5.6/pandapower/converter/pypower/from_ppc.py#L344-L362)

## Original-source admission and competing explanations

The four original PV buses with no online generator are 58, 1689, 1724 and 1776. Relabeling these buses as PQ leaves both engines' measured states unchanged and allows the original source auditor to reach the next checks on the edited copy. MATPOWER passes that copy. The candidate fails exactly two local PV controls. Adding an online condenser at the four buses instead changes MATPOWER terminal power by up to 0.1402 MW or MVAr. In the candidate, each appended unit becomes a fixed-injection device behind an earlier offline record and the candidate state stays unchanged. The unmodified original receives an indeterminate decision for all 34 states. No result establishes the intended control at the four orphan buses.

Slack bus 1320 has a 0.00004172 pu difference between source bus VM and generator VG. Setting the common target to the source bus voltage moves both engines' terminal outputs by up to 0.2243 MW or MVAr while leaving the large cross-engine gap. Setting the common target to the online generator VG preserves the original states within numerical precision. Moving only the PQ initialization at the four orphan buses by 0.005 pu changed native terminal results by at most 1.27 × 10⁻⁹ MW or MVAr.

Each reported terminal was independently recomputed at that engine's own voltage using the source branch admittance matrices. Across all 34 states, the largest discrepancy was 8.25 × 10⁻¹⁰ MW or MVAr. The largest independent nodal generation-minus-demand discrepancy was 1.98 × 10⁻⁹ MW or MVAr. Both engines therefore reported numerically consistent terminal flows for their respective states, including on the original case.

## Reproduction and limits

The primary orphan and voltage-target tests were registered first. The row-order hypothesis was registered after inspecting historical orientation-only mappings and before the new native runs. The result diagnoses one selected, public, fixed-topology MATPOWER 8.1 benchmark at one operating point and software version. Each of the 17 interventions is a paired re-solve on that case. No field operating data, economic rows, source arrays or solved vectors are packaged here.

The archived solver digest is `72f208aefa0189bc07dca059f73c692285741d33fe15bf50c1fe318cafe0b4d0`. The workflow extracts and verifies that archive, acquires the source at its declared commit, runs native Octave MATPOWER and the extracted pandapower solver, then checks both the supplied copy and untouched original. The machine ledger includes hashes, decisions, observed roles, signed extreme values and source keys. The CSV includes every condition. [Native run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51432343166) · [Primary protocol](PROTOCOL.md) · [Permutation protocol](GENERATOR_ORDER.md) · [All paired endpoints](endpoints.csv) · [Case-level evidence](evidence.json)
