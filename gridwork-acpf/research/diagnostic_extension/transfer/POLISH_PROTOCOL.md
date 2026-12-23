# Prospective Polish extension after reviewing the first two networks

The initial 36-cell design and predictions are frozen. During that experiment, the pinned product's provenance check identified prior full solves on case89pegase in its regulator study. This new trial tests a different published network and inventories any exact-name matches in the original product. A related Polish summer case, case2737sop, appeared in the preceding six-network panel. This registration was made after inspecting partial French and PEGASE outcomes and before solving the selected Polish case.

Select MATPOWER 8.1 **case2746wop**, the 2003–2004 winter off-peak Polish model supplied by Roman Korab. The source tables declare a single type-3 bus 28 and two online generators, source rows 9 and 10 (row 8 offline). Each online interval is [-10,220] MVAr. Their aggregate interval is [-20,440] MVAr. This model tests a multi-generator reference bus. No new source will replace an inconvenient result.

Use the same pinned engines, native profiles, auditor, 120 s solver deadline, demand multipliers (98%, 100%, 102%), cutoffs (>1e-4 pu bus voltage, >1e-3 pu single branch terminal P/Q on the system base) and unchanged source row ordering as the initial experiment. Widen only online reference rows 9 and 10 in the third treatment, keeping offline row 8 unchanged. Record every termination, native trace, state and receipt. This adds 18 native solves and nine comparisons.

* W1. All three basic pairs converge below both cutoffs.
* W2. Native MATPOWER's original and widened Q-limit reference stays at 28, and all six Q-limit pairs converge below both thresholds.
* W3. Basic aggregate reference Q lies within the original online interval at all three loads. Compare the aggregate-screen flag, with 0.0001 MVAr margin on this base, to the actual Q-limited reference-change trace per condition. Aggregate headroom can conceal an individual unit limit.
* W4. Widening the two online reference machines produces no change above either cutoff in MATPOWER's own solved state at any load.

A timeout or engine error makes comparisons requiring the missing state unassessable. W1/W2 explicitly predict convergence and therefore fail in a nonconvergent stratum. Summarize provenance and scores separately. This is a sensitivity study on public offline models. No population accuracy or runtime ranking is implied.
