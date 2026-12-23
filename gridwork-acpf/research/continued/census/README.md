# How often does an original PGLib file put an offline generator first?

This study counted a specific input condition in all 66 typical-operations cases at the root of PGLib-OPF v23.07. At a regulated bus, an offline first generator and a later available generator can cause a first-row-only importer to assign the control role to the unavailable machine. No generator records were inserted, reordered or modified.

**26 of 66 evaluated sources** contained at least one such bus. The census tracked 28,374 regulated buses, including 364 exposed PV buses and 1 exposed reference buses. Byte identities, raw source-row numbers and non-exposed counts are preserved in the ledger.

## Availability groups

| Native category | PV buses | Reference buses |
|---|---:|---:|
| No generator rows | 3 | 8 |
| All generators offline | 1,866 | 1 |
| One online unit, no offline units | 20,219 | 31 |
| Multiple units, all online | 5,485 | 23 |
| Mixed, online row first | 371 | 2 |
| Mixed, offline row first | 364 | 1 |

## Source and family denominators

| Filename family | Selected | Assessed | Naturally exposed |
|---|---:|---:|---:|
| activ | 1 | 1 | 0 |
| as | 1 | 1 | 0 |
| c | 1 | 1 | 0 |
| epigrids | 5 | 5 | 3 |
| epri | 1 | 1 | 0 |
| goc | 19 | 19 | 6 |
| ieee | 5 | 5 | 0 |
| ieee_dtc | 1 | 1 | 0 |
| ieee_rts | 2 | 2 | 0 |
| k | 8 | 8 | 7 |
| lmbd | 1 | 1 | 0 |
| pegase | 6 | 6 | 0 |
| pjm | 1 | 1 | 0 |
| pserc | 1 | 1 | 0 |
| rte | 8 | 8 | 7 |
| sdet | 3 | 3 | 3 |
| snem | 2 | 2 | 0 |

The 66 assessed sources had 66 distinct file contents and 65 distinct labeled branch-multiset topologies. 26 such groups contained an exposed file. The ledger lists every member of a repeated topology group. The wiring fingerprint retains parallel and offline branches while ignoring row order and endpoint direction. Common operating scenarios or source families do not provide independent observations.

## All naturally exposed sources

| Source | PV buses | Reference buses |
|---|---:|---:|
| pglib_opf_case500_goc.m | 8 | 0 |
| pglib_opf_case588_sdet.m | 5 | 0 |
| pglib_opf_case793_goc.m | 4 | 0 |
| pglib_opf_case1888_rte.m | 2 | 0 |
| pglib_opf_case2000_goc.m | 12 | 0 |
| pglib_opf_case2312_goc.m | 9 | 0 |
| pglib_opf_case2736sp_k.m | 22 | 0 |
| pglib_opf_case2737sop_k.m | 19 | 0 |
| pglib_opf_case2746wop_k.m | 19 | 1 |
| pglib_opf_case2746wp_k.m | 16 | 0 |
| pglib_opf_case2848_rte.m | 3 | 0 |
| pglib_opf_case2853_sdet.m | 1 | 0 |
| pglib_opf_case2868_rte.m | 1 | 0 |
| pglib_opf_case3012wp_k.m | 24 | 0 |
| pglib_opf_case3022_goc.m | 5 | 0 |
| pglib_opf_case3120sp_k.m | 33 | 0 |
| pglib_opf_case3375wp_k.m | 24 | 0 |
| pglib_opf_case4661_sdet.m | 46 | 0 |
| pglib_opf_case4917_goc.m | 25 | 0 |
| pglib_opf_case6468_rte.m | 8 | 0 |
| pglib_opf_case6470_rte.m | 25 | 0 |
| pglib_opf_case6495_rte.m | 26 | 0 |
| pglib_opf_case6515_rte.m | 23 | 0 |
| pglib_opf_case10192_epigrids.m | 1 | 0 |
| pglib_opf_case20758_epigrids.m | 1 | 0 |
| pglib_opf_case78484_epigrids.m | 2 | 0 |

## Provenance and limitations

The roster was frozen before reading these original generator matrices for this census. Prior work had already identified individual affected networks. Every regulated bus's type, count, available count, first source row and first available source row were evaluated independently by a Python reader of the literal file and GNU Octave executing the original case. An initial native run left 23 observations unassessed because Octave's minimum aggregation wrote NaN for an empty group. Replacing only that empty-group sentinel with zero restored the specified row convention. Both runs are linked below.

PGLib is a curated optimization benchmark collection. The counts describe source representation in this fixed archive. The ability to converge, numerical discrepancy magnitude, real grid operation and the behavior of another conversion pipeline each require separate measurements. Family grouping here uses filename suffixes. Relabeled or related networks can appear in different topology groups.

[Frozen protocol](PROTOCOL.md) · [Roster](roster.json) · [Source-level ledger](census.json) · [Initial cross-check](https://github.com/SufianTA/PowerAgentBench/actions/runs/51448376633) · [Corrected dual-reader run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51449092364)

## Reproduce

Create an empty native output directory. Set PGLIB_DIR to the absolute path of the pinned PGLib checkout and NATIVE_DIR to that output directory. From this study directory, run the following commands with GNU Octave and Python 3.10 or later.

```sh
octave-cli --quiet native_read.m
python census.py "$PGLIB_DIR" "$NATIVE_DIR" reproduced.json
cmp census.json reproduced.json
python report.py
```
