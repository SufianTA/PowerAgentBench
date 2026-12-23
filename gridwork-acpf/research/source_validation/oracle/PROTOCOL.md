# Prospective test of finite AC source equations

## Decision and scope

Freeze before running the reviewer. Primary endpoint: count source-inconsistent states admitted by the full offline reviewer. Secondary endpoints: false rejection, indeterminate outcomes, exact terminal localization, maximum absolute residual on valid cases, and comparison with the shipped convergence, voltage-magnitude and terminal-blind baselines. Compute all expected labels from a separate manufactured-solution construction. Never infer a label from any product verdict. A mismatch stays in the ledger even if investigated or fixed. Report changes to the design separately.

Target the public PowerGrid adapter review 1.1.0 tag `powergrid-adapter-review-v1.1.0` at `5c67ff28fa6d50cb85a8c4b139b3451515fc1a4a`. Run its real `adapter_review/review.py trial` with tolerance 1e-6 and one repeat and independently exercise `one` on representative input. Assess its documented MATPOWER balanced AC contract, finite generator bounds, local regulation and fixed slack per island. Ignore stability, uniqueness, individual dispatch at shared buses, branch thermal ratings and operating limits outside this contract. All sources are synthetic.

## Locked sample and comparisons

Use seeds 1211 through 1234 inclusive. Build 24 distinct small sources, each with noncontiguous external bus IDs, independently permuted source and result bus rows, an energized reference, a local PV bus, a PQ bus with a fixed-output unit, an unowned PQ bus, a parallel circuit with unequal parameters, a source-oriented complex non-unit tap and phase shift, charging, bus shunts, an offline circuit and an offline generator. Alternate transformer endpoint orientation, positive/negative phase shift, and system MVA base. Include examples with an additional independently anchored island and isolated bus. Cover the basic profile plus reactive-limit target, upper and lower modes. Generate candidate phasors first. Form a dense complex nodal admittance matrix using a transformed branch incidence operator and a diagonal series/charging primitive. Compute network injections as V times the conjugate of Ybus V. Compute terminal exports in source order via branch port operators. Construct demands and schedules from that independent reference. Retain offline rows.

For each seed exercise the following prespecified families:

* Valid manufactured state; an exact whole-turn angle representation; and a different result bus-row order with all keyed fields moved together.
* Separate additive errors on P and Q at each end of each branch, including offline branches. Distinguish source row and terminal. Grade location and quantity for each single-coordinate mutation.
* Separate errors in voltage magnitude, voltage angle, reported generation P and Q, including balanced signed exchanges between buses, forged generation on an unowned or isolated bus, and nonzero generation on a bus with only an offline unit.
* Constant phase shifts with terminal powers and injections preserved (including a single-island shift when available); inconsistent fixed P and Q schedules masked by corresponding changes in reported generation or by offsets at other buses; and source-admissible aggregation controls with a redistribution of two online units on the same bus.
* Exchange unequal parallel branch measurements while preserving total power, and swap the two physical terminals of a transformer. Include an independently recomputed state for a changed PV setpoint or reactive bound as appropriate to test the selected profile.
* Use absolute mutations materially above the 1e-6 normalized threshold, with a separate well-separated below/above-threshold terminal pair. Do not label floating-point equality at the threshold.

Report one row per independent source and variant, include the result generator and rerun instructions, and retain any minimized counterexample with the original source identity, expected behavior and measured behavior. This is finite deterministic qualification. The 24 seeds carry the independent-source count. The correlated variants are coverage units, not independent observations or an estimate of deployment prevalence.
