# Post-outcome generator profiles

The independent replay reran all 78 original arm attempts and reproduced every scientific value in the first case ledger exactly. The comparison excludes run identifiers and wall-clock timing. The profiles collect descriptive source and native role evidence after unblinding. The original preregistration and outcomes remain available. [Executed replay](https://github.com/SufianTA/PowerAgentBench/actions/runs/51433383454) · [case and bus profiles](profiles.json)

## Why 11 source cases lacked a paired result

All three native arms had the same 11 unavailable networks. Eight exhausted the registered Newton solve at published dispatch: LMBD-3, EPRI-39, DTC-162, GOC-179, PSERC-240, IEEE-300, SNEM-1803 and GOC-2000. This identifies nonconvergence under the measured settings. Feasibility of a different dispatch or existence of another solution was outside the trial.

The other three sources did not have an online generator at the designated reference. GOC-500 has one offline unit at reference bus 311. RTE-1888 and RTE-1951 each designate bus 1320 with no generator rows. Both Python arms reported a missing reference. MATPOWER raised an indexing error in `update_z` for these three cases. Every native source loaded and passed the source-structure checks. Dropping cost or generator metadata would leave the inputs to the measured power flow unchanged.

## Which regulated buses differed

| Source | PV buses with an offline first row and a later online row | Metered native buses that missed their common online VG by more than 1e-6 pu | Largest departure |
|---|---|---|---:|
| 197 SNEM | None | None | All within tolerance |
| 588 SDET | 184, 186, 365, 455, 545 | 184, 186, 365, 455, 545 | 0.122805 pu at 365 |
| 793 GOC | 151, 224, 236, 579 | 151, 224, 236, 579 | 0.0338533 pu at 236 |

Every flagged bus in the two SDET-derived cases mapped its first offline row to an inactive native regulating generator and its later online rows to fixed-injection devices. Every source PV or slack bus with at least one online unit and a common online setpoint was checked. MATPOWER met every one of those setpoints in all three sources. Both SDET-derived cases lacked conflicting online setpoints at any regulated bus. Cross-engine state differences propagate beyond the affected buses.

The full basic audit for GOC-793 failed local PV control. SDET-588 also declares 43 PV buses without an online generator. Bus 3 triggered the first audit refusal, which made that source's full basic audit indeterminate even though all native terminal measurements were available. SNEM-197 and GOC-793 had zero PV buses with this missing-generator condition. `profiles.json` includes every flagged native device role, the complete voltage-deviation list and all 26 source eligibility profiles. This observational alignment supplies a mechanism prediction. The larger prospective representation experiment applies one controlled intervention per eligible family. [Prospective protocol](permutation/PROTOCOL.md)
