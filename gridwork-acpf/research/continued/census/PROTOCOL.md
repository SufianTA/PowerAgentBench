# Natural generator-order exposure in PGLib v23.07

This registration freezes the cohort and endpoints before this census reads the generator rows. Previous project releases deliberately investigated named networks and revealed positive examples. This is a descriptive census of a fixed public collection; selection is exhaustive, not blinded to the earlier results.

## Cohort and unit of analysis

Use every regular `.m` file directly under the root of [PGLib-OPF v23.07](https://github.com/power-grid-lib/pglib-opf/tree/dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3), commit `dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3`. The frozen roster records path, Git blob identity and byte length for all 66 files. Include every size. Exclude the perturbed-model subdirectories and all files outside the root. Report filenames and reasons for unreadable, malformed or unsupported sources. Retain their place in the denominator. Do not impute a negative result.

## Primary endpoint

For each original bus of MATPOWER type 2 (PV) or type 3 (reference), retain the original generator-row sequence. Count a naturally exposed bus when its first generator record has GEN_STATUS <= 0 and some later record at the same bus has GEN_STATUS > 0. Count each source positive if it has at least one such bus. Preserve exact positive bus IDs and one-based first/first-online row numbers. Separate PV from reference. Count generator service using GEN_STATUS, regardless of the active-power injection. A generator with zero output can be online. Preserve the status of isolated/PQ buses outside the endpoint.

Include per-type denominators: total regulated buses, with no generator records, only offline, one online and no offline, multiple all online, mixed online-first, mixed offline-first. A sole online row and an all-online group with multiple rows are distinct controls. Report sources and buses, all input failures, and counts by case filename family suffix (all tokens following the case-size token, including IEEE DTC and IEEE RTS). Grouping by a name does not imply statistical independence. No resampling, prevalence confidence interval or extrapolation to utilities.

## Deduplication and checks

Count distinct raw source digests. Independently group by a SHA-256 fingerprint of sorted bus IDs and the sorted multiset of unordered source-branch endpoint ID pairs, retaining parallel lines and offline branches. This ignores direction, bus labels' row order, dispatch, service states and electrical parameters. A labeled-topology group is positive if any member is positive. Report group membership and any mixture of outcomes. It cannot identify arbitrary bus relabeling or prove that sources with different wiring have independent origins.

Inspect the original source matrices without modifying the records. For all readable cases, compare the classification of each regulated bus against a separate native Octave evaluation of those source matrices. Flag mismatches explicitly. The endpoint counts the presence of a source-order condition. Solver convergence, physical discrepancy magnitude, platform prevalence and operational harm require separate outcome measurements. Preserve this registration if verification uncovers a parsing or implementation error.
