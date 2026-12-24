# Two new hosted PowerArena jobs on the three-bus PV fixture

**Later hosted runs on December 23, Pacific.** Five additional uploads completed both reference-bus orders, both Q-limit orders, and the original-order RTS-73 redispatch. [Ten new hosted outputs, measurements and executable checks](2026-12-23-reference-capability/MEASUREMENTS.md)

On December 23, 2026 at 20:59 UTC, PowerArena's anonymous custom runner executed two synthetic MATPOWER case files. Both files have the same PV bus and the same offline and online generators. One puts the offline generator first; the other swaps those two rows. The host verified both MATPOWER 8.1 and pandapower 3.5.6 on each file. For each solver, the row swap produced identical bus voltage magnitudes, angles and all four reported terminal components on all three branches. This is a negative result for the hosted PV path. [Sanitized numerical ledger](ledger.json) · [Versioned fixture and permutation code](https://github.com/SufianTA/PowerAgentBench/tree/e316e4f202f5b65aefc321db66ff56f38bbd1c79/gridwork-acpf/research/generalization/arena_path)

| Comparison | Max voltage magnitude, pu | Max angle, degrees | Max terminal P, MW | Max terminal Q, MVAr |
|---|---:|---:|---:|---:|
| MATPOWER, offline-first vs online-first | 0 | 0 | 0 | 0 |
| pandapower, offline-first vs online-first | 0 | 0 | 0 | 0 |
| MATPOWER vs pandapower, offline-first | 0 | 8.88e-16 | 2.84e-14 | 2.27e-13 |
| MATPOWER vs pandapower, online-first | 0 | 8.88e-16 | 2.84e-14 | 2.27e-13 |

Both solvers reported zero P and Q on the out-of-service row and approximately 28 MW and 49.5443 MVAr on the in-service row at PV bus 2, following its new source-row identity. All four solves took three iterations. The host's custom-case verifier returned `verified`. The downloadable reference-check fields were empty, as expected for a user-supplied model. Both engine-to-engine and row-order metrics above were computed from the downloaded tables, matched by bus and branch identifiers. Each maximum covers all three buses or both ends of all three branches as appropriate. At the 100 MVA system base, the inter-solver reactive-power maximum is 2.27e-15 pu.

| File | Original SHA-256 | Hosted disposition |
|---|---|---|
| pv_offline_first.m | `bd987a456c5c367118d1a5b137b5b25dcea0974a71a42e7aabac97902d21e806` | Complete, both solvers verified |
| pv_online_first.m | `11b5fc5b0dc667da066c0ac2eef5be6db250975f9ddfa2d0716fe4c62a6dc20a` | Complete, both solvers verified |
| ref_offline_first.m | `440a568e6aefbe78f8862ca6dc94fecfd619e20c7b0bc716798148071cde1d63` | Browser parser recognized 3 buses, 3 generators and 3 branches. Hosted submission stopped at the daily upload quota before a solve. |
| ref_online_first.m | `1164d74015dd2bbac9c120f14acdc3aded95cc3c8c1497a1bf56a85663952703` | Unsubmitted after the shared quota response. No hosted REF pair is available. |

The service reported a daily limit of five files per browser, resetting at 00:00 UTC. Only two new jobs produced hosted measurements in this experiment. The profile was `pf-basic-v1`, including a case start, 50-iteration ceiling and a 1e-8 pu convergence tolerance. The site footer displayed suite `demo-acpf`, harness `745ce61` and default converter PowerIO 0.12.5. The archives identify PowerIO 0.12.5 and leave the execution-specific harness Git SHA empty. The site displayed the original filenames, while the archive normalizes the filename to `upload.m` and records the exact submitted hash and byte count. The ledger includes hashes of both downloaded archives. Private result links and internal run identifiers are omitted.

## Reproduce

1. Generate both orderings using `prepare` in the versioned [fixture script](https://github.com/SufianTA/PowerAgentBench/blob/e316e4f202f5b65aefc321db66ff56f38bbd1c79/gridwork-acpf/research/generalization/arena_path/trial.py). Match the SHA-256 values above.
2. Choose each file in PowerArena, select **Basic**, select only **matpower** and **pandapower**, and choose **Run**. After completion, use **Download all results**. Today’s numerical rows came through this public interface. [PowerArena uploader](https://powerarena.dev/upload/) · [Upload terms](https://powerarena.dev/terms/)
3. Run `python verify.py` in this folder to recompute the comparisons from the archived numerical rows using the Python standard library. If holding the original private archives, name them `pv_offline_first.zip` and `pv_online_first.zip` and place them alongside the original two input files. Run `python verify.py --archives DIRECTORY` for a byte-level source and evidence comparison. A new hosted rerun has distinct timing and archive hashes and should be compared on its numerical results.
