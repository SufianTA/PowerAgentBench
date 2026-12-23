# Prospective generator representation replication

The registered rule selected 5 sources, one per family, from 17 typical-operations PGLib sources with 2,001–4,500 buses. Native MATPOWER returned 3 original solutions; 3 sources admitted the prescribed insertion and 3 had complete numerical pairs for every engine. 3 networks exhibited the registered stock counterexample and 3 of those passed the patched-converter invariance endpoint.

A counterexample requires MATPOWER to preserve the original voltages and terminal powers when an offline copy of one online PV generator is inserted before it, while the stock converter changes at least one quantity by more than 1e-6 pu. All online generator rows, network parameters and setpoints are identical across the two inputs.

| Case | Source PV bus | MATPOWER pair | Upstream stock pair | Patched pair |
|---|---:|---|---|---|
| pglib_opf_case2312_goc.m | 24 | Pass (0, 0) | Fail (0.00070337, 0.015936) | Pass (5.0404e-14, 3.2366e-12) |
| pglib_opf_case2383wp_k.m | 10 | Pass (0, 0) | Fail (0.0098572, 0.14946) | Pass (0, 0) |
| pglib_opf_case2848_rte.m | — | ij(_,1): out of bound 0 (dimensions are 1x0) | Unobserved original reference | Unobserved original reference |
| pglib_opf_case2853_sdet.m | — | Newton did not converge in 50 iterations | Unobserved original reference | Unobserved original reference |
| pglib_opf_case2869_pegase.m | 32 | Pass (0, 0) | Fail (0.018599, 1.02) | Pass (0, 0) |

Parentheses give maximum absolute voltage-magnitude and branch-terminal component changes, respectively, in pu. A failed or missing original reference ends that network's registered pair. The ledger retains each variant, the online source row, converted device roles, numerical endpoints and cross-engine differences.

## Agreement with the native reference

| Case | Stock, original | Stock, offline copy | Patched, original | Patched, offline copy |
|---|---:|---:|---:|---:|
| pglib_opf_case2312_goc.m | 1.13867 | 1.13867 | 3.4708e-12 | 3.28598e-12 |
| pglib_opf_case2383wp_k.m | 5.96881e-12 | 0.14946 | 5.96881e-12 | 5.96881e-12 |
| pglib_opf_case2869_pegase.m | 3.12461e-12 | 1.01997 | 3.12461e-12 | 3.12461e-12 |

Entries are maximum absolute terminal-power component differences from MATPOWER in pu. On each observed network, the duplicate became an inactive regulating generator in stock and an inactive fixed-injection device after the patch. The original online row correspondingly became a fixed-injection device in stock and retained voltage control after the patch.

[Preregistration](https://github.com/SufianTA/PowerAgentBench/commit/afd4d0aa5abcb7fdb43c5abc5c909233ab83a5da) · [Frozen cohort](cohort.json) · [Run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51433955907) · [Measured ledger](permutation.json)
