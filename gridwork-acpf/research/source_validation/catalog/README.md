# Which stock MATPOWER cases can the PowerArena source reviewer grade?

The released reader parses **27 of the 78 model files (34.6%)** in the MATPOWER 8.1 data directory. **19 of 78 (24.4%)** also pass the source-model checks required by the physics reviewer. All 78 load in MATPOWER itself under Octave 8.4.0. The complete inventory has 84 original files. The other six are contingency/scenario tables. All six were tested by the reader and refused as case sources.

| Measurement on the original files | Result |
| --- | ---: |
| Native MATPOWER `loadcase` succeeded | 78 / 78 models |
| Released `parse_source` succeeded | 27 / 78 |
| Native version and physical array shapes matched in parsed cases | 27 / 27 |
| Exactly equal baseMVA, bus, gen and branch numerical entries, in source row order | 1,833,896 / 1,833,896 |
| Passed the released topology, bus/regulator and target checks | 19 / 27 parsed |
| Full native basic PF solutions accepted in the frozen size-selected sample | 3 / 3 |

The stock catalog includes multiple related variants. Each tracked case filename counts once. These proportions describe this edition's data directory. The [frozen protocol](PROTOCOL.md) specifies the scope, predictions and sample. The [per-file receipt](catalog.json) contains byte counts, original Git blob and SHA-256 identities, native field inventories and dimensions, parser decisions, first rejection reasons, source eligibility, exact numeric comparisons and native-solution residuals. The implementation locks the same four code blobs found in the tagged reviewer distribution. [Original data directory](https://github.com/MATPOWER/matpower/tree/1a828c7af590714499284e36ee9c81273388c594/data) · [Prediction commit](https://github.com/SufianTA/PowerAgentBench/commit/f86453a4f9773d3dd82a7cc5e41532fbcea76154) · [Primary run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51426050477)

## Where coverage stops

| First released parser rejection among 51 native-loadable cases | Cases |
| --- | ---: |
| Executable or unsupported source syntax | 24 |
| Unsupported or repeated field | 13 |
| Matrix row lacks recognized finite literal syntax | 8 |
| Unsupported bus width | 4 |
| Nonliteral scalar entry | 2 |

The first unsupported field was `gentype` in seven cases, `bus_name` in five and `areas` in one. The four width rejections have native 17-column bus, 25-column generator and 21-column branch matrices. Each field/syntax reason marks the point where the released parser stopped. Further constructs may occur later in the same file.

Eight parsed RTE models then hit the same source precondition. In each, a regulated bus had no online generator. The first affected bus is 58 in `case1888rte`, 241 in `case1951rte`, 172 in `case2848rte`, 93 in `case2868rte`, 47 in `case6468rte`, and 155 in `case6470rte`, `case6495rte` and `case6515rte`.

The 19 eligible originals are `case4_dist`, `case4gs`, `case5`, `case6ww`, `case9`, `case9Q`, `case9target`, `case17me`, `case18`, `case24_ieee_rts`, `case30`, `case30Q`, `case30pwl`, `case39`, `case60nordic`, `case89pegase`, `case300`, `case1197` and `case13659pegase`.

## Native solution checks

The frozen sample selected the smallest eligible network, lower median and largest, with filename as the tiebreaker. Native MATPOWER Newton AC PF used the basic profile (Q-limit enforcement off). The released physics reviewer reconstructed both branch terminals, checked scheduled injections, bus generator totals, reference conditions and local PV voltage regulation at tolerance 1e-6.

| Native case | Buses | Generators | Branches | PV checks | Maximum reported terminal residual (pu) | Maximum scheduled-injection residual (pu) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| case4_dist | 4 | 2 | 3 | 1 | 2.43e-14 | 2.69e-9 |
| case24_ieee_rts | 24 | 33 | 38 | 10 | 1.66e-14 | 2.31e-12 |
| case13659pegase | 13,659 | 4,092 | 20,467 | 4,091 | 2.64e-12 | 2.29e-9 |

All three converged and received an accepted native-state decision. A hosted PowerArena review additionally requires the original uploaded bytes, matching ZIP metadata and SHA receipts, supported PowerIO provenance/profile, zero declared bus restatements, matching UIDs, units and eligible solver output. This census supplied native MATPOWER outputs directly. It measured zero new hosted ZIPs.

## Exploratory extension after the census

A second run attempted native basic AC PF for **every eligible case**. All **19/19 released-reader cases** converged and passed the full physics check. The maximum residual was **5.84e-9 pu** for scheduled injections on `case89pegase`. The primary census receipt from this run matched the first run byte for byte.

The separate experimental reader, `terminal-literal-bus-names/v1`, adds one terminal display field. Five original files end with `mpc.bus_name` containing one literal quoted label per bus. The candidate delegates ordinary cases to the release reader, enforces the label count and permits only a restricted quoted-string alphabet. Unknown fields, dynamic construction, extra assignments, malformed strings and mismatched counts still trigger a refusal. This candidate is available only in the research directory.

| Original-byte comparison | Released reader | Candidate |
| --- | ---: | ---: |
| Parsed model files | 27 / 78 | 32 / 78 |
| Passed source-model checks | 19 / 78 | 24 / 78 |
| Native basic AC solutions accepted across eligible cases | 19 / 19 | 24 / 24 |
| Exact agreement with native physical entries | 1,833,896 / 1,833,896 | 1,851,335 / 1,851,335 |

The five newly eligible originals are `case14`, `case_ieee30`, `case57`, `case118` and `case145`. Each passed the full native basic physics check. All 27 original parses retained their dimensions, native comparisons and model-gate decisions. The eight RTE models retained their original source-gate refusals. The candidate refused 46 model files at the syntax stage. These results cover the pinned stock cases and the malformed-input checks in this study. [Exploratory receipt](exploratory.json) · [Expanded run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51426774200)

The grammar is also available through a separately versioned, importable PowerArena reviewer and portable ZIP. Its complete-archive qualification uses original upload hashes, native solution CSVs and the same archive-binding and terminal-physics engine. [Download and qualification](qualified_reader/RELEASE.md)

## Reproduction

With the study repository checked out, a separate clean checkout of the pinned MATPOWER commit, Python 3.10+ and Octave on PATH, run the following commands.

```sh
study=gridwork-acpf/research/source_validation/catalog
python "$study/study.py" /path/to/matpower catalog.json
python -m unittest discover -s "$study" -p test_bus_names.py -v
python "$study/explore.py" /path/to/matpower catalog.json exploratory.json
```

The native step executes MATPOWER's stock case functions only after verifying every catalog .m file against the pinned Git tree. Temporary matrices and native outputs stay local to the run. The published receipts contain measurements and upstream identities.
