# Redispatched RTS-73 from an observed cold Newton start

All three implementations converged from a flat start on the 40 PQ buses and zero starting angles on all 73 buses. Across both generator orders and both reactive-limit settings, all 12 cold runs used four Newton iterations. Starting away from the OPF witness preserved the earlier distinction at generator 33 on bus 123. Direct import and native MATPOWER differed by **3.34212338 Mvar** in that machine's Q despite agreeing on bus injections and branch flows. The source-mapped equivalent reproduced native MATPOWER's machine allocation within **7.77 × 10⁻¹² Mvar** over all four cold comparisons.

## What entered each solver

The inputs were the two previously published [literal AC-feasible RTS-73 cases](../PowerGrid_RTS73_Redispatch_Cases.zip). The case SHA-256 values and comparison thresholds were registered before execution. The protocol's phrase “reversed reference-unit orderings” is imprecise. The two exact file hashes identify an original order and the reversal of four complete generator records at **PV bus 101**. The electrical phase reference is **bus 113** in both files. [Registered protocol](https://github.com/SufianTA/PowerAgentBench/commit/f4fd927bcffd19df27108707f0b01108fe58a3df)

The warm run kept the source VM and VA. The cold run set PQ magnitudes to 1 pu, kept the common active-generator VG at each of the 32 PV buses and the one reference bus, and set all angles to zero. The warm reference angle was already zero. All 40 PQ magnitudes changed, by up to 0.049999997 pu. All 72 non-reference angles changed relative to bus 113, by up to 18.949792°. The two starting states therefore differ after fixing the phase gauge. Octave checked exact equality of every other source field between starts, including all 99 generator rows and all 120 branch rows. The roster has zero offline generators, so this particular run supplies no empirical offline-machine test.

The original AC-OPF dispatch, topology, demand, control targets and generator capabilities were held fixed. The solver received the original PG and QG columns from the derived cases. Under PF, the reference balances active power and regulated buses supply their solved reactive injections. Each converter's treatment of parallel machines determines its individual output rows.

| Implementation | Actual observation point and bus identity | Warm iterations | Cold iterations |
|---|---|---:|---:|
| MATPOWER 8.1 | First MP-Core polar-power nodal mismatch called from `nleqs_newton`. Ordered by the native `i2e` mapping. | 1 | 4 |
| Direct pandapower | Actual `V0` argument entering pandapower's Newton routine after conversion. Mapped to source bus IDs using the live bus lookup. | 0 | 4 |
| Source-mapped equivalent | Same pandapower observation after combining machines at supported common-voltage buses. The source bus mapping was checked independently of the generator reconstruction. | 0 | 4 |

All 24 actual first vectors matched the registered inputs within 1e-10 pu/degrees. Every observed cold vector matched exactly at the stored precision. The maximum warm magnitude discrepancy was 2.23 × 10⁻¹⁶ pu. MATPOWER reports the native Newton count from its final math model. For each pandapower run the recorder also captured every native Newton call, and observed one call. All 12 new warm comparisons gave zero difference from the archived warm receipt on voltage, terminals, aggregate generation and unit P/Q. The pandapower paths kept explicit source VM/VA arrays under `init="auto"`, Newton–Raphson, a 1e-9 MVA tolerance, a 50-iteration cap and disabled alternative engines. MATPOWER used polar Newton, 1e-10 pu and a 50-iteration cap. Iteration counts describe those settings and implementations.

## Numerical comparisons

The rows below give maximum differences across the four cold conditions for each importer. The electrical test checks bus voltage magnitude, slack-relative wrapped voltage angle, both oriented branch-terminal P/Q components and active/reactive generation summed by original bus. Per-machine P and Q are a separate test. Limits are 1e-6 pu for component errors on a 100 MVA base and 1e-5 degrees for angles.

| Cold comparison against native MATPOWER | Max Vm (pu) | Max angle (°) | Max terminal P/Q (pu) | Max bus generation P/Q (pu) | Max source unit P (MW) | Max source unit Q (Mvar) | Electrical / machine passes |
|---|---:|---:|---:|---:|---:|---:|---|
| Direct | 6.67e-16 | 1.14e-13 | 3.25e-14 | 7.58e-14 | 4.78e-12 | 3.34212338 | 4/4 and 0/4 |
| Source-mapped equivalent | 6.67e-16 | 8.53e-14 | 4.30e-14 | 8.65e-14 | 3.76e-12 | 7.77e-12 | 4/4 and 4/4 |

At source unit 33 in the cold basic run, MATPOWER gave 35.26220642 Mvar and the direct importer gave 31.92008304 Mvar. Independent reconstruction on the original circuit checked power balance at every bus and both terminal powers on every branch. Across all 12 cold runs, the maximum residuals were 1.20e-12 pu for active nodal balance, 1.66e-12 pu for reactive nodal balance, and 2.96e-14 pu for either terminal's P or Q. All 12 cold-versus-warm paired comparisons and all 12 within-start order comparisons met both electrical and machine thresholds. The largest cold-versus-warm terminal gap across the three implementations was 9.36e-10 pu.

In each cold limits-enabled run of the equivalent, the reference Q trace had one entry at 109.96375760 Mvar, inside bus 113's 0–240 Mvar aggregate bounds. This verifies initialization independence for the observed allocation on one redispatch of one synthetic network. It leaves active-limit switching, other dispatches and hosted PowerArena execution open. The original scheduled RTS-73 case still lacks the two [native Q-limited comparisons](../../parallel_reference/README.md) reported in the preceding study.

## Verify or rerun

From this directory run `python endpoints.py` with Python 3.10+ to recompute every recorded comparison and independent circuit residual. The original-source equations and comparison logic live one directory above this checker, so use a checkout of the repository. The pinned [native workflow](../../../../../.github/workflows/gridwork-rts73-cold-start.yml) runs Octave/MATPOWER and pandapower from fresh checkouts and verifies both literal case digests before solving. Runtime in the [successful run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51454605707) used Ubuntu 24.04, Python 3.12.16, GNU Octave 8.4.0, NumPy 2.4.6, SciPy 1.18.1 and pandapower 4.0.0. The full-stack trace in the ledger identifies MP-Core's actual first Newton evaluation.

| File | SHA-256 |
|---|---|
| [All source input matrices used for PF, full starting vectors, solver states, per-stage observations and warm comparison states](cold_observations.json.gz) | `e9857bb3bc60d5c5a7a91ab20e954a7259954c3b8e87138f966682fd36f7cc10` |
| [Machine-readable endpoints](cold_endpoints.json) | `e29734d4032a59993cf4bb8e1e400aaaaedaa97b0940938a7172003c64f301d3` |
