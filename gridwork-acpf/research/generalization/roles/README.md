# Does the first generator row get voltage control when it is offline?

These tests address an availability error in pandapower's MATPOWER/PYPOWER importer. At a PV bus the native converter represents voltage control with one `gen`; at a reference bus the representative is an `ext_grid`. The tested upstream implementations selected the first generator row at that bus, including an offline row. All later units could then be mapped to fixed injections. MATPOWER selects its regulated bus types using in-service generation. [MATPOWER bustypes](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/lib/bustypes.m) · [Tested upstream converter](https://github.com/e2nIEE/pandapower/blob/9860f086ccfa9b3a578b5a7c5c6a536e832fa183/pandapower/converter/pypower/from_ppc.py)

Upstream issue 2685 and its October/November 2026 discussion already established how co-located active units are classified and why further units lose voltage-control behavior. This study isolates the offline-first condition, measures its network consequences and tests a candidate correction within the existing one-regulator convention. [Original report](https://github.com/e2nIEE/pandapower/issues/2685) and [contributor's prior native check](https://github.com/e2nIEE/pandapower/issues/2685#issuecomment-6608073656).

## Candidate change and regression

The candidate keeps the source generator matrix and row numbers intact. For each original bus it selects the first in-service row in source order, with first-row fallback when all are offline. It takes the reference or PV voltage target from that same selected row. It leaves the status of every native device bound to its original row. Conflicting setpoints among multiple simultaneously active units, Q-limit switching and machine-level economic dispatch are outside this trial.

Use an isolated checkout of upstream commit `9860f086ccfa9b3a578b5a7c5c6a536e832fa183` with its normal test environment. Apply [online-representative.patch](online-representative.patch) with `git apply /path/to/online-representative.patch`, install that checkout, and run `python /path/to/test_native_roles.py`. The test imports pandapower normally, constructs a three-bus case and checks both physical results and source generator identities. Running it on the unmodified upstream checkout reproduces the defect. The November transformer-fix merge has slightly different source context; its equivalent patch is [merge-online-representative.patch](merge-online-representative.patch). The two generator-role patches target alternative revisions.

## Measured maximum single-component terminal difference versus native MATPOWER 8.1

| Unchanged input, current development revision | Ordinary converter | With role patch |
|---|---:|---:|
| Three-bus, offline unit before available PV | 32.93219 MVAr | 1.99e−13 |
| Three-bus, offline unit before available reference | No reference bus available | 1.99e−13 |
| French 1,888 buses | 4.69146 MVAr | 9.14e-10 |
| PGLib SNEM-197 control | 7.53e−12 | 7.53e-12 |
| PGLib SDET-588 | 133.13048 MVAr | 6.48e-10 |
| PGLib GOC-793 | 228.38681 MVAr | 1.81e-10 |

Each table entry is the maximum over both terminal directions and P/Q quantities, with each component in MW or MVAr. The GOC-793 worst baseline was sending-end reactive flow at row 218. On SDET-588 it was receiving-end reactive flow at row 237. Two independent revisions were each exercised with and without the candidate across 13 small conditions and four public sources, yielding 68 software-condition outcomes. This count does not represent 68 independent grids. The trial preserved unavailable results, including the ordinary converter's missing reference in the miniature case. All available reference data came from Octave MATPOWER at the pinned 8.1 release.

The three PGLib files were selected after a broader trial showed which assessable external cases had affected transformers. They are a diagnostic transfer test. Later larger-family experiments use a separately registered selection. State agreement with MATPOWER here does not change source ambiguities: the original French and SDET-588 files contain regulated buses without online generators. The benchmark's conservative full-source decision can still abstain.

[Registered protocol](PROTOCOL.md) · [Selected external follow-up](EXTERNAL_FOLLOWUP.md) · [Machine-readable endpoints](endpoints.json) · [Four-arm native CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51433603414) · [French single-bus and joint counterfactuals](../control/README.md)
