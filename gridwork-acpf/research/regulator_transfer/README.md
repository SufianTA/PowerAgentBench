# When voltage-control policies disagree

A solver can satisfy its network equations while leaving a generator at an incompatible reactive limit. The question here is operational for benchmark designers: after one unconstrained power flow, can we prioritize cases on which permanently fixing a reactive limit and permitting voltage-control recovery produce materially different answers? We tested a one-linear-solve forecast before deciding what to ship.

**Result.** The forecast missed the predeclared detection target. The deployed auditor therefore checks a returned state directly. The forecast is an optional research prioritization signal.

## What ran

The [locked protocol](https://github.com/SufianTA/PowerAgentBench/blob/40396e17da147b389c963b39790f7e4cbb98b26d/gridwork-acpf/research/regulator_transfer/PROTOCOL.md) prescribed eight test templates, eight operating points per template, policy budgets, thresholds and failure reporting. Three different development templates supplied 24 development attempts. The original Texas case was excluded. A positive requires two completed comparable solves, a physically checked freeze-only state, a physically and directionally checked release-aware state, and maximum bus voltage magnitude difference greater than 0.0001 pu. The two arms share their basic solution and use the same AC solver and switching order. The forecast receives neither constrained result.

| Decision rule | Alerts | True positive | False positive | True negative | False negative |
| --- | ---: | ---: | ---: | ---: | ---: |
| Any initial Q-bound violation | 18 | 4 | 14 | 9 | 0 |
| At least two initial violations | 16 | 4 | 12 | 11 | 0 |
| Coupled first-order voltage forecast | 3 | 3 | 0 | 23 | 1 |
| Directional/electrical audit of completed freeze-only result | 5 | 4 | 1 | 22 | 0 |

All four rows share the 27 comparable cases in the original 64-attempt test. The last row has more information. Sixteen basic solves and five constrained comparisons did not finish within the protocol. Sixteen scenarios on two templates had at least one bus declared PV with no online generator. The protocol preserved the source declaration and did not assign a comparison label. These cases have no binary labels. At the same three-alert budget, rankings by initial breach count or magnitude each identified zero positives. Four positives across three templates are too few for a general sensitivity estimate. None of the six comparable unchanged native operating points was positive. [Full case-by-case table](results/holdout.csv) · [All status and cost counts](results/holdout-score.json) · [Full paired measurements](results)

The forecast missed IEEE 57 at native demand and half reactive capability. Buses 2, 3 and 12 initially hit limits. A further clamp on bus 9 changed the state so that buses 2 and 3 had to release. The largest final voltage discrepancy was 0.00056052 pu. The forecast examines the first simultaneous change and could not see that next control round. [Portable source input and provenance](fixtures)

## Independent tests

- **Analytical test.** A three-bus AC family admits an exact release threshold on its high-voltage branch. Changing coupling between two regulators can reverse the correct decision while leaving their initial limit violations identical. A finite-perturbation example also produces a false positive in the actual sparse predictor. A standard-library root calculation, enumerated masks, PYPOWER and the implemented screen were checked against the analytical construction. [Derivation and 405 constructed points](analytic/README.md)
- **Second numerical formulation.** All 32 scenarios on the four small held-out networks were attempted using independently assembled PYPOWER admittances and a SciPy hybrid root finder. The projected Q equation uses no final control mask. The 24 independently audited roots all agreed with release-aware voltage magnitudes within 2.02e−11 pu. Each of the four primary positives is included. Four basic starts and four independent-root attempts did not yield usable solutions. [Plan](independent_plan.md) · [Verified independent run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51270826636)
- **Exploratory scope correction.** After the primary run, we separately reclassified generatorless PV buses as PQ on the two unsupported templates. This admits ten more comparisons among sixteen attempts. On RTE 1888 with original load and capabilities, the first-order forecast missed a voltage gap of 0.000809 pu. [Results](results)
- **Native-capability replication.** A separate, prospectively specified 20-attempt study used five new templates with the original generator capability limits and active demand. Twelve were comparable. Four, all on RTE 1951, had material differences. Original demand on that network, after prescribed bus-type normalization, produced a maximum gap of 0.00426049 pu. The forecast identified the three inconsistent frozen regulators in that case. Eight observations on two other networks were ineligible because of unbounded Q limits in the locked finite-bound study harness. Results are not pooled across designs. [Replication protocol, full records and input details](replication)

## System decision and cost

The [auditor](../../regulation_audit/) reconstructs the electrical state and assesses each original local PV bus using its voltage setpoint and the sum of online Q limits. It returns accepted, inconsistent or indeterminate, with source identifiers and quantitative witnesses. The [local service](../../system/API.md) accepts a case and candidate at `POST /api/regulation-audit`. [Production HTTP replay](https://github.com/SufianTA/PowerAgentBench/actions/runs/51271159474) reproduced the reference classification on all 27 comparable held-out frozen states. Its five flags included an RTS 24 result that violated its control condition but stayed below the study's voltage-difference threshold.

In this offline evaluation, always running both policies used 279 Newton linear solves on comparable cases, versus 221 for running freeze-only and requesting release-aware only on failed audit. Running release-aware directly used 203. Across all attempted inputs the respective counts are 860, 802 and 688. These count linear solves of different dimensions and exclude stopwatch speed claims. Directly running the release-aware policy costs less here when the engine is under the evaluator's control. An independent post-solve audit is useful when an external candidate has already arrived.

The production service separately supports explicitly unbounded controls in JSON via the documented signed bound strings. A [native MATPOWER basic-profile run on PEGASE 1354](https://github.com/SufianTA/PowerAgentBench/actions/runs/51272034379) exercised 259 PV buses and preserved the distinction between missing data and unlimited capability. This product test leaves every frozen research denominator unchanged.

## Reproduce and interpret

A [fresh full rerun](https://github.com/SufianTA/PowerAgentBench/actions/runs/51272091209) re-evaluated the public source files and verified all 88 primary and development rows, including case identity, switching masks, labels, predictions, numerical differences and confusion matrices, against the original receipts. The independent complementarity step also passed.

[Reproduction commands and data](REPRODUCE.md) · [Original protocol](PROTOCOL.md) · [Scorer](score.py) · [Development table](results/development.csv) · [Auditor CLI and JSON contract](../../regulation_audit/README.md)

Known switching failures, complementarity formulations and active-set prediction predate this study. See Zeng et al. (2023), [incorrect switching and load margins](https://doi.org/10.1016/j.ijepes.2022.108905), Pirnia et al. (2013), [mixed complementarity and voltage recovery](https://doi.org/10.1049/iet-gtd.2012.0592), and Xiang and Molzahn (2025), [predicting PV/PQ initialization](https://molzahn.github.io/pubs/xiang_molzahn-peci2025.pdf). The contribution here is the prospectively tested disagreement decision, a checkable counterexample, a quantified comparator, and a production-path test with retained failures. Steady-state outputs under these explicit local-control assumptions do not establish dynamic stability or actual grid operating conditions.
