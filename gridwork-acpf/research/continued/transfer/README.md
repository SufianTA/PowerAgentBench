# A generator split can reverse a cross-engine comparison when reactive limits are active

On case30 and case118, MATPOWER's voltage and power solution was invariant to representing one plant by two available units with identical voltage targets and proportional capabilities. The unmodified pandapower direct importer also matched MATPOWER on the original representations. In the enforced-limit profile, putting the smaller unit first caused the direct path to exceed the registered comparison tolerance on both cases. Putting the larger unit first restored agreement. The PV-equivalent preparation preserved all three measured quantity families exactly under representation changes on every assessable case/profile.

[Original three-source registration](https://github.com/SufianTA/PowerAgentBench/commit/102a536d0da3abe8bfcb8270e629696ee78c3466) · [Separate three-source extension](https://github.com/SufianTA/PowerAgentBench/commit/3ff6d7df8cb9199f2238cb85f3b9176a1fff1ab4) · [Executed implementation](https://github.com/SufianTA/PowerAgentBench/commit/1c3f351fc1a63fd3c6782d802b3556cc0805fc00) · [Native run and downloadable original-state artifacts](https://github.com/SufianTA/PowerAgentBench/actions/runs/51449339463)

## Why the comparison changes

At the selected PV bus, one source generator was replaced by two active rows. All dispatch, reactive capability and MVA-base quantities split 1:7, and both rows retained the same target voltage. No other electrical circuit data changed. The MATPOWER solution stayed invariant on all six sources in both profiles; its largest difference across any within-engine contrast was 3.66e-15 pu across the three endpoint families. The original direct importer assigns voltage regulation to the first machine and puts a subsequent machine in its static-generator table. With the smaller machine first, the regulator can reach its own reactive bound while the plant aggregate still has available capability. The public source-equivalent preparation preserves aggregate reactive capability and remaps computed results to the source units. [Prior classification discussion](https://github.com/e2nIEE/pandapower/issues/2685) · [Candidate implementation used](https://github.com/SufianTA/PowerAgentBench/blob/cb5bf72af9e36ae05dc01fd0298499273fdb2126/gridwork-acpf/research/continued/aggregate/equivalent.py)

| Original to small-unit-first, direct importer with Q limits | Case118, source bus 1 | Case30, source bus 2 |
|---|---:|---:|
| Voltage magnitude, original → small first (pu) | 0.955000 → 0.956739 | 1.000000 → 0.989402 |
| Total generation at the split bus (MVAr) | -3.103908 → -0.625000 | 31.998982 → 7.500000 |
| Largest oriented terminal change (MVAr) | 1.517733 | 17.622616 |
| Terminal at the winning source branch | Row 2, receiving end of 1→3 | Row 1, sending end of 1→2 |
| Same comparison after PV-equivalent preparation | Zero on all measured quantities | Zero on all measured quantities |

## Original and extension cohorts

Each source has three input representations (original, smaller unit first, larger unit first), two control profiles, and three engines (native MATPOWER, direct pandapower and the same native pandapower after equivalent preparation). Each cohort therefore has a fixed denominator of 54 attempted combinations. The primary cohort yielded 30 measurements. The extension yielded 54. The table records a representation change only when a numerical comparison exists.

| Cohort | Source | Selected PV bus | Measured / attempted | Direct basic | Direct enforced limits | Equivalent, both profiles |
|---|---|---:|---:|---|---|---|
| Primary | case14 | 2 | 6 / 18 | Unobserved | Unobserved | Unobserved |
| Primary | case57 | 2 | 6 / 18 | Unobserved | Unobserved | Unobserved |
| Primary | case118 | 1 | 18 / 18 | Invariant | Small-first differs | Invariant |
| Extension | case9 | 2 | 18 / 18 | Invariant | Invariant | Invariant |
| Extension | case30 | 2 | 18 / 18 | Invariant | Small-first differs | Invariant |
| Extension | case39 | 30 | 18 / 18 | Invariant | Invariant | Invariant |

“Differs” means at least one maximum change exceeded 1e-6 pu comparing the representations within one engine; on case30 and case118 all three quantities exceeded the threshold. The between-engine endpoints were computed separately within the identical representation. Across the 24 assessable direct-versus-MATPOWER comparisons, 22 were within tolerance and two exceeded it. All 24 equivalent-versus-MATPOWER comparisons fell within tolerance. The largest component gaps across those 24 were 9.74e-11 pu in voltage magnitude, 8.84e-10 pu in oriented terminal powers and 1.09e-9 pu in total split-bus Q. The comparison is for specified fields on a contributor-run benchmark and is separate from an official PowerArena verdict.

All case14 and case57 buses have zero nominal base kV in these published MATPOWER sources. Their per-unit native MATPOWER runs succeeded; every direct and equivalent pandapower attempt for these two sources raised a floating-point error during the native solution. The experiment used no assumed kV values. Case9 and case39 supplied assessable agreement controls in both profiles. The evidence concerns fixed taps, single-bus generator splitting and these six named sources; it gives no prevalence estimate for operational systems.

## Reproduce and inspect

Run `python verify.py` from this directory with Python 3.10+. The standard-library verifier opens [transfer.json.xz](transfer.json.xz) and [states.json.xz](states.json.xz), checks state-object hashes, all 108 attempts, every numeric or unassessed comparison and the maximum-error bus/branch row/component. `states.json.xz` deduplicates identical data using SHA-256 on canonical JSON; each attempt points to its full state including original-order bus magnitudes, every branch-terminal reading and total split-bus reactive generation. Both compressed files can be read directly with `json.load(lzma.open(path, "rb"))`.

For a fresh native reproduction, follow [the exact workflow](../../../../.github/workflows/gridwork-capability-transfer.yml). It checks out native MATPOWER 8.1 and the pinned pandapower revision, verifies the equivalent code's bytes against its named commit, materializes the perturbed cases, runs both control profiles at source-case initialization, and records software digests. The static generator-cost rows are duplicated when splitting a machine purely to preserve case-array alignment; this experiment solves power flow, not economic dispatch. Eligibility is checked on the unchanged source before any engine is run. The native artifact additionally contains the modified arrays and raw Octave results.
