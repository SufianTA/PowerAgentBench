# A voltage-angle discrepancy can pass its tolerance and still fail validation

The upstream pandapower converter validator advertises separate tolerances for voltage magnitude (pu), angle (degrees), branch active power (MW) and reactive power (Mvar). On the tested development revision, the comparator groups magnitude with angle and groups active with reactive power. In effect, the smaller enabled threshold in a group governs every quantity in that group. Disabling one member can still leave it checked through its companion. A change to the comparator indexes each physical quantity and both appropriate branch ends separately. The patch does not alter the network, solve, reported values or declared thresholds. [Upstream comparator](https://github.com/e2nIEE/pandapower/blob/9860f086ccfa9b3a578b5a7c5c6a536e832fa183/pandapower/converter/pypower/from_ppc.py#L653-L679) · [Candidate diff](quantity-tolerances.patch)

## Native control on generator identity and physical units

A clean GitHub runner downloaded the actual [public 1.1.0 regression kit](https://github.com/SufianTA/PowerAgentBench/releases/download/powergrid-conversion-generalization-v1.1.0/PowerGrid_Converter_Regression_Kit.zip), confirmed SHA-256 `6df54aa214956912ad155b502ca6e45bdfeabb429cfb23f2af98afa775c67472`, and followed its clean-checkout before/after commands. The stock checkout reproduced the two known regressions. The distributed five-method suite passed after the two released patches. A third comparator correction also passed that suite and the complete upstream PPC test module with 36 passes and one existing expected failure. The native run is an automated reproduction. [First run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51448361347) · [Fresh-run repeat and transfer](https://github.com/SufianTA/PowerAgentBench/actions/runs/51448644621)

The constructed grid contains a slack unit, a co-located online fixed injection, an offline row, and an online fixed injection at the other bus. The native converter preserves these source-row identities. There are 24 controlled reading conditions, applied to three converter arms. Every reading mutation is reversed before the next observation. Summing reactive power per bus is the upstream comparison contract: an equal-and-opposite transfer within a bus was correctly accepted; moving Q across buses was rejected. Equal-and-opposite P on two different units at the same bus was correctly rejected after applying the earlier active-power repair. [Registered conditions](PROTOCOL.md) · [Native rows](identity.json)

| Converter | Correct decisions / 24 | False acceptances | False rejections |
|---|---:|---:|---:|
| Unmodified development revision | 10 | 2 | 12 |
| With both released changes | 12 | 0 | 12 |
| With additional quantity-specific comparator | 24 | 0 | 0 |

For example, adding 0.000003 degrees to the reported angle should pass the default 0.00001-degree tolerance. The unmodified and 1.1.0 validators rejected it against the 0.000001-pu magnitude threshold. A 0.00003-degree change remained rejected after the correction. Both directed line ends received independent active/reactive checks, including negative controls above threshold. All 72 decisions and the four source-row identities reproduced on the second runner.

## Six-case transfer using finite reporting precision

The six selected PYPOWER 5.1.19 networks were each solved with native PYPOWER. The release-patched direct pandapower importer and native solver supplied the comparison state. Only the reference angles were rounded to five decimal degrees. The comparison used the documented bus thresholds, with generator and branch quantities disabled to isolate this test. Within each successful network, native states and numerical discrepancies were identical before and after the comparator change. [Prospective roster and design](PRECISION_PROTOCOL.md) · [Native precision ledger](precision.json)

| Network | Full-precision angle gap (degrees) | Rounded angle gap (degrees) | Released verdict after rounding | Additional correction |
|---|---:|---:|---|---|
| case9 | 1.78e-15 | 4.56e-6 | Rejected | Accepted |
| case14 | Unavailable | Unavailable | Unobserved | Unobserved |
| case30 | 1.13e-8 | 4.68e-6 | Rejected | Accepted |
| case57 | Unavailable | Unavailable | Unobserved | Unobserved |
| case118 | 2.97e-10 | 4.98e-6 | Rejected | Accepted |
| case300 | 1.45e-11 | 4.99e-6 | Rejected | Accepted |

All four available full-precision comparisons passed in both arms. All four rounded outputs remained within both declared bounds, with magnitude differences no greater than 9.74e-11 pu. The native pandapower solves for case14 and case57 both encountered an invalid division in this setup. Their numerical comparisons remain unobserved. The experiment isolates five-decimal presentation on these four assessable grids and does not measure how frequently outside users round their outputs. This is an importer validation experiment on a contributor fork. PowerArena uses a separate path and was not part of this experiment.

## Post hoc check of the two unavailable models

Both source files use zero for every nominal bus kV. The unchanged cases failed again. For each case, a subsequent sensitivity run replaced only this column with a uniform positive scale, first 110 kV, then 220 kV. Native PYPOWER voltages, angles and all terminal P/Q were bitwise unchanged across all three choices. Both positive variants then solved in pandapower. Its bus magnitudes and angles were bitwise equal between 110 and 220 kV in each case. With five-decimal reference formatting, the peak angle discrepancy was 4.53e-6 degrees on case14 and 4.99e-6 on case57, below the 1e-5-degree limit. The released comparator rejected all four positive variants and the quantity-specific patch accepted them. These are two source cases under two modified input conventions. The original panel retained four assessable cases of six. The chosen nominal values stand for normalization conventions, not real installed equipment ratings. [Follow-up protocol](NOMINAL_PROTOCOL.md) · [Follow-up measurements](nominal.json) · [Native run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51449368606)

## Reproduce

The [PowerGrid_Converter_Conformance_Kit.zip](kit/PowerGrid_Converter_Conformance_Kit.zip) contains all three production diffs and the separate upstream test-fixture correction. Its single runner checks both earlier regressions plus the 24 controlled conditions in stock, released, and fully corrected modes. [Clean-checkout instructions](kit/README.md) · [Deterministic rebuild and separate extracted-kit run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51449864112).

Run `python verify.py` from this directory to recompute both published decision tables using the standard library. For a native rerun, use the [workflow recipe](../../../../.github/workflows/gridwork-reading-identity-study.yml) in a full tagged or commit-pinned repository checkout. To test a maintained upstream copy, apply `quantity-tolerances.patch` from this folder on the tested upstream revision, then run `trial.py` with the independent downloaded kit as documented in the workflow. This patch also applies directly to an untouched checkout of that revision. Source excerpts in the diff use the [upstream BSD 3-Clause license](PANDAPOWER_LICENSE.txt).

The fixed-tolerance comparisons use a strict less-than acceptance boundary as in the original comparator. The measurements pertain to the supported result fields and finite supplied readings. No claim is made about operational deployment, population error rates, or individual-unit reactive-power accuracy from a bus-level comparison.
