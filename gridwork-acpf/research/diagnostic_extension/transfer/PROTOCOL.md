# Prospective load-transfer replication

Frozen before running this extension. Use published offline MATPOWER 8.1 source, commit `1a828c7af590714499284e36ee9c81273388c594`, and PowerGrid CLI code at `571a76e99246320b1a9867d1fe520ca9ec88a4eb`, with the same numerical engine and source admission rules as the original six-network panel. The original French nominal case and its result are already known. All perturbed and cross-network outcomes are predictions, not independent human replication.

## Factorial design

Use the original RTE `case2848rte` and a different European computational benchmark, `case89pegase` (89 buses, 210 branches). Pre-selection used published source tables, not solved states. PEGASE's type-3 bus 913 has a single online generator with finite Q capabilities [-269.94, 772.11] MVAr. Both datasets concern European networks; this is an independent source family in the program's experiment, not geographic independence. Record prior mentions of the exact PEGASE name in the pinned lab repository and distinguish textual catalog or prior execution.

For each, scale every source PD and QD by a common factor 0.98, 1.00 or 1.02. Hold generator P schedules, source voltage settings, initial phasors, network, original base and shunts fixed. This is a controlled load sensitivity whose balancing-dispatch assumption is part of the design. No operational interpretation. At each load:
* native basic, original source;
* native one-at-a-time Q-limit enforcement in MATPOWER, native Q-limit profile in PowerGrid, original source;
* same Q-limit study, changing only online original type-3 generator Qmin/Qmax to [-10000000,10000000] MVAr. Preserve the setpoint.

There are 18 paired operating conditions and 36 native executions. Fit no models and switch no cases after results. Convergence, timeouts (120 seconds per solver), source/engine/report errors and shared-auditor decisions are separate. Compare native positive voltage magnitudes and both terminal P/Q component outputs on the original source rows. The named materiality cutoffs are strictly greater than 1e-4 pu bus magnitude or 1e-3 pu terminal power component on the system MVA base. These are study cutoffs, not operating limits. Use pinned Newton tolerance 1e-8 and engine-native 50-iteration option as before; cumulative iteration semantics differ.

## Predictions and recorded outcomes

P1: nominal French original Q-limit reference sequence equals 1759 → 19 → 2578, and widening the original reference capability suppresses switching, leaves bus 19 at 12 MW and falls below both cutoffs. P2: that *full mechanism* transfers to both perturbed French loads, operationalized as the same original switch sequence, material inter-engine difference before widening, no switch after, and differences below both cutoffs after. P3: all six basic pairs converge and stay below both cutoffs. P4: the PEGASE family has no original-reference switch or material inter-engine discrepancy in any of the three Q-limited original runs; widening the original reference yields no material change in MATPOWER's own solution. Failed prediction cells remain on record and missing results will be labeled unassessable.

Record each original and final native reference bus and the actual sequence from MATPOWER's verbose solver trace using the saved ext2int index map; verify the last trace switch equals the final reference bus. For the French network record solved P/Q, source schedule and final bus type at bus 19 (total online generation, before/after). For PEGASE record the original reference bus dispatch without implying a fixed P schedule there. Retain every condition's input digest, native outputs, receipt and native log as a workflow artifact. Permanent compact ledgers and a comparison figure accompany the outcome.
