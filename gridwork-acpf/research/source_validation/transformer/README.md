# Native transformer conversion and source-oriented power metering

**Upstream comparison, December 23, 2026.** This study measured pandapower 3.5.6. The upstream transformer changes from November 13 already correct both orientation and charging. On the same 20 constructed fixtures the upstream build and the metered adapter each passed 20. On IEEE 300 their discrepancies were both near floating-point precision. The original measurements stand; they establish reproducibility on the older release and do not establish a new transformer fix or an accuracy advantage over corrected upstream. The follow-up isolates an independent generator-role issue. [Upstream change](https://github.com/e2nIEE/pandapower/pull/3330) · [Measured comparison](https://github.com/SufianTA/PowerAgentBench/actions/runs/51432162384) · [Follow-up research](https://github.com/SufianTA/PowerAgentBench/tree/gridwork-acpf-solver-v1/gridwork-acpf/research/generalization)

A pandapower 3.5.6 adapter for conventional balanced AC power flow, evaluated against original MATPOWER 8.1 cases. It normalizes transformer orientation before import, meters each charging contribution with a native shunt, and projects native series and shunt results back to the original branch terminals. The unmodified source is used independently for admission. MATPOWER and the adapter receive the same public case. This implementation is opt-in.

## Which change made the difference?

The controlled native panel compared ordinary import, orientation normalization alone, explicit charging meters alone, and both. The IEEE 300-bus benchmark was selected after the earlier adapter refused charged reversed row 382. Its stock worst row was 337. Those are different observations. The French follow-up was selected after the earlier tap-only converter left two own-state terminal mismatches. These two real cases are diagnostic follow-ups. The negative controls and constructed conditions are reported in full.

| Network and measure | Ordinary import | Orientation alone | Charging meters alone | Combined adapter |
|---|---:|---:|---:|---:|
| IEEE 300, maximum own-state terminal residual, MW or MVAr | 1,204.66173 | 4.71e−11 | 1,204.66175 | 4.25e−11 |
| IEEE 39 control, maximum own-state terminal residual | 1.11e−11 | 1.11e−11 | 1.11e−11 | 1.11e−11 |
| French 1,888-bus case, source initialization, maximum own-state terminal residual | Failed to converge | 0.73301 MVAr | Failed to converge | 5.17e−10 |
| Constructed cases passing full source checks, out of 20 | 5 | 11 | 10 | 20 |

On IEEE 300 the combined adapter reversed 16 transformer rows and installed eight native shunts. Its maximum voltage-magnitude difference from native MATPOWER was 1.41e−13 pu; the largest difference between their reported terminal quantities was 1.81e−10 MVAr. The orientation-only arm also passed, identifying the effective repair on this benchmark. On IEEE 39 no rows or charging elements changed.

On the French case, orientation alone left discrepancies on two same-voltage phase-shifting rows. Adding native meters brought every own-state terminal quantity below the study threshold. Full source admission remained indeterminate because original regulated bus 58 has no online generator. The two engines' terminal reports still differ by up to 4.69146 MVAr and voltage magnitude by 0.001096 pu. A terminal calculation cannot adjudicate the control interpretation or the intended state.

## Electrical model

Let the MATPOWER tap be on the from side, with magnitude t and angle φ, branch series impedance z and total charging susceptance b. When converting a low-voltage-first transformer to high-voltage-first order, the adapter swaps the ends, sets the new tap to (1/t, −φ), scales the series impedance to t²z, and reverses the angle bounds. MATPOWER's zero-coded tap uses t=1. The charged series row is then represented as an uncharged native transformer plus two native shunts at the original buses. Their nominal powers in the pandapower load sign convention are −baseMVA·b/(2t²) at the original from bus and −baseMVA·b/2 at the original to bus. They scale with squared local voltage magnitude. The code adds the actual solved shunt P and Q readings to the corresponding series terminal in the native results table. No predicted current is used to manufacture an observed export. See the [MATPOWER branch convention](https://matpower.app/manual/matpower/Branches.html).

The orientation-only comparison keeps charging on the native transformer. When a source row is flipped its normalized charging is b/t². Full-source checks use the unchanged case. The native terminal reference uses PYPOWER's sparse branch-admittance matrices and the candidate's own bus state. Agreement with the separate GNU Octave MATPOWER run measures a different property.

## Reproduce

The [native workflow](../../../../.github/workflows/source-transformer-repair.yml) installs pinned engines, obtains the upstream cases from MATPOWER commit `1a828c7af590714499284e36ee9c81273388c594`, executes native Newton AC solves and saves the full trial receipts. The [registered main design](PROTOCOL.md), [French follow-up](FRENCH_FOLLOWUP.md) and [component ablation](ABLATION.md) give the selection order. [ledger.json](ledger.json) preserves the first combined trial. [ablation.json](ablation.json) gives the four-way comparison, native shunt readings, every discrepancy above threshold, per-engine source witnesses and controls.

For the solver command, dependencies, status semantics and a redistributable two-bus input, see [KIT.md](KIT.md). Source contracts are limited to fixed-topology, positive-sequence AC PF using the native pi transformer model and the original orientation and unit conventions. A compound native device is projected to its original source boundary before comparison. Native thermal loading, control switching, protection, physical operations and OPF limits remain outside this validation.
