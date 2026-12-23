# PGLib external transformer panel

The frozen comparison covers all 26 typical-operations PGLib-OPF v23.07 source files through 2,000 buses. Each native engine attempted one fixed-dispatch Newton power flow per source. A source-terminal pass requires every active/reactive terminal component to agree with the original branch equations at the returned voltages within 1e-6 pu.

## Paired source-terminal results

| Source cases | Registered | Both assessed | Both pass | Stock fail → metered pass | Stock pass → metered fail | Both fail | Unavailable pair |
|---|---:|---:|---:|---:|---:|---:|---:|
| All sources | 26 | 15 | 10 | 5 | 0 | 0 | 11 |
| Known or related benchmarks | 18 | 12 | 10 | 2 | 0 | 0 | 6 |
| External, no prior labeled topology match | 8 | 3 | 0 | 3 | 0 | 0 | 5 |
| All with changed transformer plans | 12 | 5 | 0 | 5 | 0 | 0 | 7 |
| External with changed plans | 5 | 3 | 0 | 3 | 0 | 0 | 2 |
| All unchanged controls | 14 | 10 | 10 | 0 | 0 | 0 | 4 |

All attempted cases remain in the registered column. Each source file contributes once to a paired category. Related topologies and shared source families limit statistical independence. The affected set is the union of transformer rows reoriented or assigned charging meters.

## Independent-reference agreement

| Arm and scope | Cases | Source terminals assessed | Own-state terminal pass | MATPOWER comparisons | Voltage and terminal agreement | Basic audit accepted |
|---|---:|---:|---:|---:|---:|---:|
| matpower, all | 26 | 15 | 15 | — | — | 12 |
| stock, all | 26 | 15 | 10 | 15 | 10 | 8 |
| candidate, all | 26 | 15 | 15 | 15 | 13 | 11 |
| matpower, external | 8 | 3 | 3 | — | — | 2 |
| stock, external | 8 | 3 | 0 | 3 | 0 | 0 |
| candidate, external | 8 | 3 | 3 | 3 | 1 | 1 |
| matpower, external affected | 5 | 3 | 3 | — | — | 2 |
| stock, external affected | 5 | 3 | 0 | 3 | 0 | 0 |
| candidate, external affected | 5 | 3 | 3 | 3 | 1 | 1 |

Reference agreement requires both maximum voltage-magnitude and branch-terminal component differences at or below 1e-6 pu. The source audit also tests bus-level physical consistency. A missing native solution or unavailable terminal vector leaves a pair unassessed.

## External families

| Conservative family | Sources | Affected | Paired affected | Repaired | Regressed | All-case paired coverage |
|---|---|---:|---:|---:|---:|---|
| ieee_dtc | 162_ieee_dtc | 1 | 0 | 0 | 0 | 0/1 |
| lmbd | 3_lmbd | 0 | 0 | 0 | 0 | 0/1 |
| sdet | 588_sdet, 793_goc | 2 | 2 | 2 | 0 | 2/2 |
| snem | 197_snem, 1803_snem | 2 | 1 | 1 | 0 | 1/2 |
| western_us | 179_goc, 240_pserc | 0 | 0 | 0 | 0 | 0/2 |

2 of the 5 registered external families witnessed a repair under the predefined rule. The following cases are the entire external subset with paired observations. Both SDET-derived cases retain a substantial difference from the native MATPOWER state after passing the terminal equation check.

| External case | Changed rows | Stock own-state error (pu) | Metered own-state error (pu) | Metered vs MATPOWER max voltage difference (pu) | Metered vs MATPOWER max terminal difference (pu) | Metered basic audit |
|---|---:|---:|---:|---:|---:|---|
| 197_snem | 122 | 1.4352 | 2.9843e-14 | 7.9936e-15 | 1.037e-13 | accepted |
| 588_sdet | 53 | 32.79 | 2.5798e-12 | 0.1228 | 1.3313 | indeterminate |
| 793_goc | 42 | 8.1513 | 9.9384e-13 | 0.033853 | 2.2839 | inconsistent |

## Missing outcomes

| Arm | Stage | Cases | Native or measurement reason |
|---|---|---:|---|
| candidate | solve | 8 | ValueError: LoadflowNotConverged: Power Flow nr did not converge after 50 iterations! |
| candidate | solve | 3 | ValueError: UserWarning: No reference bus is available. Either add an ext_grid or a gen with slack=True |
| matpower | solve | 3 | CalledProcessError: Command '['octave-cli', '--quiet', '/home/runner/work/PowerAgentBench/PowerAgentBench/gridwork-acpf/research/generalization/external/native.m']' returned non-zero exit status 1. |
| matpower | solve | 8 | ValueError: MATPOWER Newton did not converge |
| stock | solve | 8 | LoadflowNotConverged: Power Flow nr did not converge after 50 iterations! |
| stock | solve | 3 | UserWarning: No reference bus is available. Either add an ext_grid or a gen with slack=True |

## Source overlap and reproduction

The panel compared labeled branch topology against 56 historical MATPOWER models through 2,000 buses. 16 of the 26 cases matched one or more. Repeated labeled topology within PGLib: 30_as, 30_ieee. The source ledger lists every match, pin and per-case maximum. A differently labeled relative could evade this topology screen. PGLib cases were developed for OPF. The study compares power-flow implementations at their published dispatch, which may fail to converge.

Read the [preregistration](https://github.com/SufianTA/PowerAgentBench/commit/c28a96f13683f73173babe59dbac9a2453530831), [native execution](https://github.com/SufianTA/PowerAgentBench/actions/runs/51432242907), [case table](cases.csv) and [machine-readable ledger](ledger.json).

To reproduce, run the external-panel workflow on its measured revision or reproduce the checkout pins, environment and commands in [.github/workflows/gridwork-external-panel.yml](../../../../.github/workflows/gridwork-external-panel.yml). Regenerate these tables with `python report.py ledger.json --run-url <workflow-run-url>`.
