# Replication on original generator Q limits

The controlled switching difference reproduced on the 1,951-bus French RTE test network at the source operating demand and capability limits. The prescribed normalization converted 20 PV buses without online generation to PQ. Both controllers used exactly that same input. At original demand the largest voltage-magnitude difference was **0.00426049 pu at bus 817**. The largest branch-terminal P or Q difference was **0.0311271 pu**. The frozen solution violated the directional reactive-limit condition at buses **46, 817 and 908**. The release-aware output passed the independent audit. The tangent predicted exactly those three buses in that case.

## All five templates

| Pinned MATPOWER input | Attempts | Comparable pairs | Positive Q-demand multipliers | Native-demand outcome |
| --- | ---: | ---: | --- | --- |
| case30 | 4 | 4 | None | Voltage magnitudes agree |
| case_ACTIVSg500 | 4 | 4 | None | Voltage magnitudes agree after retyping 34 PV buses without online generation |
| case1354pegase | 4 | 0 | Indeterminate | The finite-bound input contract excludes an unbounded online PV generator at bus 8109 |
| case1951rte | 4 | 4 | 0.8, 1.0, 1.1, 1.2 | Maximum voltage difference 0.00426049 pu after retyping 20 PV buses without online generation |
| case2383wp | 4 | 0 | Indeterminate | Unbounded online PV generators at 180, 181, 182, 184, 185 and 186 |

The three scored templates yielded 4 positives and 8 negatives. On those 12 determinate pairs, the any-initial-limit and multiple-initial-limits screens each produced 4 true positives, 4 false positives, 4 true negatives and 0 false negatives. The frozen first-order screen and the separate post-solve audit each produced 4 true positives, 0 false positives, 8 true negatives and 0 false negatives. All positives came from the same network. These counts describe this challenge and do not establish cross-family sensitivity or the frequency of disagreements on operating grids. Positive-infinity and negative-infinity Q bounds in the two excluded source templates are genuine modeling choices. Their eight null labels are retained.

| RTE bus-Q-demand multiplier | Maximum voltage difference, pu | Frozen buses violating directional Q control | Forecast bus IDs |
| ---: | ---: | ---: | --- |
| 0.8 | 0.00052883 | 3 | 46, 817, 908 |
| 1.0 | 0.00426049 | 3 | 46, 817, 908 |
| 1.1 | 0.00554097 | 2 | 46, 817 |
| 1.2 | 0.00806133 | 2 | 46, 817 |

## Reproduce and inspect the measurements

The [prospectively committed protocol](https://github.com/SufianTA/PowerAgentBench/blob/dff01a7f2f99327fc02603b9ff80b4398a9006cb/gridwork-acpf/research/regulator_transfer/replication/PROTOCOL.md) fixes the five templates, all 20 operating points and source transformations. All demand multipliers are applied only to signed bus reactive demand. The generator bounds, setpoints, scheduled generator data, active demand, branches and shunts retain their source values. The workflow verified the Git blob identities of all six inherited method files before running the experiments.

[Review all 20 compact records](summary.json) · [Download the full compressed receipts](native-full.json.gz) · [Executed replication](https://github.com/SufianTA/PowerAgentBench/actions/runs/51271120800) · [Executable workflow](../../../../.github/workflows/gridwork-native-replication.yml)

To reproduce from the repository root, use MATPOWER checkout `e6191418d34535cd5001ad8ea8c6cdb76d157926` and the study code at `b56b2d67d1221b479c95a69936fbded03da35468`. Install Python 3.12, GNU Octave, NumPy 2.2.6 and SciPy 1.15.3. Set the two paths to your local checkout and case export directory.

```sh
export STUDY=gridwork-acpf/research/regulator_transfer
export MATPOWER_ROOT="$PWD/matpower-source" CASE_OUT="$PWD/evaluated"
export CASE_NAMES=case30,case_ACTIVSg500,case1354pegase,case1951rte,case2383wp
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
octave-cli --quiet "$STUDY/export_cases.m"
python "$STUDY/replication/native.py" --case-dir "$CASE_OUT" --matpower "$MATPOWER_ROOT" --out replication-results
```

The full receipt includes source and evaluated-case SHA-256 hashes, all normalization IDs, software versions, forecasts, budgets, mask traces and independent checks for all attempts. Its gzip SHA-256 is `da8ddf8c66e03fc5a7d183adcb818ba8540ae2016a5a31114b55f372dea00c31`.
