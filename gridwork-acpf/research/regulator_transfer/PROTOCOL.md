# Prospective test of a voltage-control disagreement screen

**Design status.** This protocol fixes the cases, transformations, thresholds, policies and readouts before running the held-out operating points. The earlier ACTIVSg2000 result motivated the mechanism and is excluded. Holding out network templates from this experiment does not imply those public cases are new to the field or that names with different sizes have independent ancestry.

## Decision

After an unconstrained PV power flow, should a benchmark evaluator spend additional nonlinear solves checking a release-aware controller? The proposed screen uses one sparse linear solve, without observing either constrained policy. A separate diagnostic uses the completed frozen solution. These approaches answer questions at different times and their costs must be reported separately.

## Data and interventions

Use pinned MATPOWER 8.0 case definitions, evaluated with their source initialization code. Development templates: case14, case39, case118. Locked test templates: case24_ieee_rts, case57, case300, case60nordic, case89pegase, case_ACTIVSg200, case145, case1888rte. The IEEE-labelled cases share history or conventions and ACTIVSg200 belongs to the same synthetic modeling program as the motivating Texas case. Report by network, not assumed independent lineages.

For each template independently multiply both bus demand columns by 0.80, 1.00, 1.15 and 1.30. Cross with Q capability factors 1.00 and 0.50, scaling each finite online generator interval around its original midpoint. Leave zero-width intervals fixed. At 1.00 preserve original capability values. Surface unsupported data and ambiguous setpoints. A native-demand native-capability scenario is recorded for every case. These are deterministic paired interventions and do not estimate field frequencies.

## Predictors fixed before constrained runs

Use the converged unconstrained basic result, the case, and no constrained output. Aggregate Q and bounds of online units at original PV buses. Skip the slack. Count initial bound exceedances greater than 1e-9 pu on system MVA base. Baselines flag any such PV or at least two. For the proposed screen simultaneously hold the initial violators at their nearest violated bounds and linearize P and Q injections once at the basic phasors. Unknowns are non-reference angles and log voltage magnitudes at original PQ buses and newly clamped buses. Schedule injection increments (bound minus calculated Q) only on newly clamped Q equations and zero elsewhere. For upper clamping, flag predicted voltage higher than the setpoint by more than 1e-4 pu. For lower clamping, flag lower voltage by more than 1e-4 pu. Fixed-Q devices cannot release. Use the first-order tangent in voltage magnitude, V + V times delta log V. Emit identities, signed estimates, budget and abstentions. Never substitute a healthy classification for an unavailable result.

## Paired control experiment

Run simultaneous freeze-only and simultaneous release-aware policies from the same basic solution, with identical AC solver, participant sets, tolerances, slack policy and seeds. Each arm has a maximum of 50 total Newton steps (including basic) and 25 control masks. Detect repeats, failures and unsupported controls explicitly. Record both arms, not only completed pairs. Use a scalar physics/controls audit independent of the switching decisions. The target is a policy disagreement, not evidence that one controller describes all actual generators.

**Primary positive:** both constrained numerical solves finish, the release-aware solution passes a 1e-6 pu electrical and directional control audit, the frozen result passes the physical fixed-injection checks apart from its targeted directional control, and max bus voltage magnitude difference exceeds 1e-4 pu. Comparable pairs below or at this value are negatives. All others are indeterminate and excluded from binary metrics with counts by reason. Secondary readouts include discrepancies in terminal power and angle, buses with wrong-direction bounds and cases with nonconvergence. A cycle or a timeout is not proof of infeasibility.

## Analysis and decision rule

Report raw TP/FP/TN/FN, sensitivity, precision and specificity for each screen on the held-out cases, conditional on determinate labels and available predictions. Also report coverage of all 64 planned test scenarios, all eight native scenarios, counts per template, comparisons at the same review budget (rank by initial breach count and excess magnitude, ties broken by case and scenario), and exposure to missed events. Report undefined rates as such. Do not use 64 correlated perturbations as independent samples or offer a population prevalence estimate.

To recommend a pre-solve triage rule for this benchmark, require at least 90% sensitivity, at least 25% fewer escalations than the any-violation baseline on the same determinate rows, and positives in at least two different test templates. A miss is never cleared for real-world operation. If thresholds fail, reject that deployment claim and exhibit counterexamples.

Separately evaluate a post-solve gate: after freeze-only, check AC and directional consistency at 1e-6 pu and request release-aware evaluation on a failed check or missing solution. Quantify empirical misses and false alerts, conditional reviewer workload, and Newton work versus always running both or running release-aware alone. A gate is allowed to leave cases unresolved. Without a fresh independent population no result constitutes a worst-case guarantee.

Publish the source versions, transformation, predictor, complete row table, failure ledger, scorer and executable decision tool. Preserve negative results. Any changed threshold or follow-up interpretation after testing is exploratory.
