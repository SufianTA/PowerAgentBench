# PowerGrid original-source validation

This research release asks a practical question: when two AC power-flow engines report different branch flows, which numbers should a maintainer investigate? The release contains an executable native solver adapter, an offline reviewer for PowerArena exports, an independent voltage-rounding analysis and reproducible studies on public MATPOWER cases. The packages operate on local files.

## Use the software

| Task | Starting point |
|---|---|
| Solve a fixed-topology case with the metered pandapower adapter and independently evaluate its output | [PowerGrid_Metered_Solver_v1.0.0.zip](transformer/PowerGrid_Metered_Solver_v1.0.0.zip) and [commands](transformer/KIT.md) |
| Check all solvers in a downloaded PowerArena result against the exact original MATPOWER source | [PowerGrid_Terminal_Attribution.zip](decomposition/PowerGrid_Terminal_Attribution.zip), then `python review-export.py results.zip original.m` |
| Explain a disagreement on both ends of every original branch | Same package, then `python compare-export.py results.zip original.m matpower pandapower`. For offline examples and precision flags, see [instructions](decomposition/README.md). |
| Read the narrower separately packaged source reviewer and its tested input grammar | [Reader release and qualification](catalog/qualified_reader/RELEASE.md) |

## Main findings

**An importer can converge and produce a physically inconsistent report.** On the IEEE 300-bus model, ordinary pandapower 3.5.6 conversion produced an own-state mismatch of 1,204.66 MVAr. The opt-in adapter reduced the maximum to 4.25e−11 MVAr. Against a separate native MATPOWER 8.1 run, the maximum corrected terminal discrepancy was 1.81e−10 MVAr. The ablation shows that orientation normalization alone sufficed on this model. Across 20 deliberately varied two-bus configurations, ordinary import passed five full-source checks, the orientation-only arm eleven, the charging-only arm ten, and the combined adapter all twenty. [Design, implementation and ablations](transformer/README.md)

**A locally correct branch report can still reflect a different solved state.** On the French 1,888-bus case, the repaired branch reports matched the original electrical model at their own voltages within 5.18e−10 MW/MVAr. The two solvers nevertheless disagreed by 4.69 MVAr at one terminal. Original regulated bus 58 lacks an online generator, so the full control review abstained. In a separate prespecified secondary analysis of 27 native condition pairs on three systems, all 270,000 terminal components were reconstructed. five pairs had differences above 0.001 MW or MVAr, and all five differences were explained by the solved voltages to numerical precision. [Native transfer receipts and separate hosted comparisons](decomposition/README.md)

**Rounded voltages can make correct flows appear wrong.** Rounding the French 2,848-bus export angles to 0.001 degree and magnitudes to 0.000001 pu produced an apparent 24.35 MW discrepancy without changing any branch value. The conditional precision calculation covered all 15,104 component values. A deliberate 2.5 MW error still left one component exceeding its allowance by at least 2.46 MW. [Derivation and controls](decomposition/PRECISION.md)

**Source coverage is measurable.** GNU Octave MATPOWER loaded 78 of 78 case candidates in the pinned MATPOWER 8.1 catalog. The original literal reader parsed 27 and the qualified reader parsed 32. Source-model prerequisites admitted 19 and 24 respectively. All 24 eligible cases passed the independent full-physics review of their native MATPOWER basic solutions. Inputs were compared cell by cell against native MATPOWER. The new grammar only admits a narrow literal bus-name list. [Complete census](catalog/README.md)

## Experiments and claims

| Evidence | Design and denominator | Distinct conclusion |
|---|---|---|
| [Native converter holdout](native/README.md) | Seven frozen public cases × three engines/arms = 21 attempts | Earlier tap-only adapter reduced the Australian case59 peak from 3,910.95 MVAr to below 2e−11. Its primary full decision remained indeterminate on missing native generator Q. A separate bound control recovered finite quantities. |
| [Physical referee](oracle/README.md) | 120 admissible and 1,664 inconsistent synthetic states constructed on 24 networks | Full checker accepted 120/120 admissible and rejected 1,664/1,664 inconsistent. Removing terminal checks admitted 824 inconsistent states. These are designed cases, so the counts do not estimate field error rates. |
| [Component ablation](transformer/README.md) | Three real benchmarks, 20 constructed transformer cases; studies retain control and convergence failures | Distinguishes series orientation from charging representation. IEEE 300 and French follow-ups were selected after earlier failures and do not constitute a new blind sample. |
| [Per-branch attribution](decomposition/README.md) | 27 primary pairs plus three intervention pairs and three replays; five historical hosted pairings reported separately | Separates voltage-state differences from disagreement with reported terminal flows. A second series-current implementation reproduced all materiality counts. |
| [Portable reader](catalog/qualified_reader/RELEASE.md) | 20 complete locally assembled PowerArena-format archive/source pairs; five newly admitted inputs used native solved states | The separate reader and combined kit provide an offline reproduction path. Original hosted comparisons are explicitly identified in their own receipts. |

## How this builds on the seven upstream PRs

These open draft contributions concern different repositories and have their own review status. The adapter and checker ship on the contributor fork. None of the seven PRs is a dependency that must be merged to run either product.

| Pull request | Engineering connection |
|---|---|
| [PowerAgentBench #20](https://github.com/Power-Agent/PowerAgentBench/pull/20) | Compared tap-adjusted and raw reactance in a screening calculation. The new native AC work tests the full transformer tap, phase and charging conventions. |
| [PowerAgentBench #21](https://github.com/Power-Agent/PowerAgentBench/pull/21) | Separated plan choice from achieved clearance. The new receipts similarly expose convergence, local physics and full-case decisions individually. |
| [PowerAgentBench #22](https://github.com/Power-Agent/PowerAgentBench/pull/22) | Separated connected and islanding outcomes. The current experiments preserve unsupported, nonconvergent and indeterminate outcomes in the denominator. |
| [PowerAgentBench #24](https://github.com/Power-Agent/PowerAgentBench/pull/24) | Reused the intact solve inside a ranking pass. This is an earlier efficiency contribution; the new study measures numerical evidence rather than ranking speed. |
| [PowerMCP #171](https://github.com/Power-Agent/PowerMCP/pull/171) | Kept GenX capacity and generation aggregation consistent. The adapter explicitly maps native meter identity and source boundary before combining readings. |
| [PowerMCP #172](https://github.com/Power-Agent/PowerMCP/pull/172) | Verified the inputs underlying a cached OpenDSS circuit. The export reviewer independently binds each result to the exact uploaded source and declared profile. |
| [PowerWF #8](https://github.com/Power-Agent/PowerWF/pull/8) | Preserved nested comparison metrics. The product exposes signed per-terminal terms and physical witnesses in machine-readable results. |

## Research objectives and status

1. **Baseline and denominators.** Freeze the upstream versions, case census, holdout treatments, thresholds and physical oracle. Completed with file-level results, explicit source abstentions and pinned workflows.
2. **Numerical contribution.** Reproduce a native importer discrepancy, isolate its mechanism and test a repair against independent native output. Completed for the IEEE 300 study and the constructed factor design. The French follow-up retains an unresolved control interpretation and a measured inter-solver difference.
3. **Usable research release.** Make the experiment runnable from a clean extraction and let another researcher evaluate an export without a hosted service. Completed through packaged CLIs, end-to-end CI and public reproduction instructions. External researcher adoption, maintainer acceptance and official PowerArena deployment require independent actions and are unmeasured.

The results apply to the tested balanced, fixed-topology AC power-flow profiles and software versions. No speed benchmark or field error-rate estimate was prespecified. The clearest independent next experiment is for a maintainer to reproduce the IEEE 300-bus failure and repair with a solver build or case selected independently of this work.

**Upstream comparison, December 23, 2026.** This study measured pandapower 3.5.6. The upstream transformer changes from November 13 already correct both orientation and charging. On the same 20 constructed fixtures the upstream build and the metered adapter each passed 20. On IEEE 300 their discrepancies were both near floating-point precision. The original measurements stand; they establish reproducibility on the older release and do not establish a new transformer fix or an accuracy advantage over corrected upstream. The follow-up isolates an independent generator-role issue. [Upstream change](https://github.com/e2nIEE/pandapower/pull/3330) · [Measured comparison](https://github.com/SufianTA/PowerAgentBench/actions/runs/51432162384) · [Follow-up research](https://github.com/SufianTA/PowerAgentBench/tree/gridwork-acpf-solver-v1/gridwork-acpf/research/generalization)
