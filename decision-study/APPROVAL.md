# Proposed PRs against the original projects
December 24, 2026 · Awaiting Sufian's approval

**Decision requested now: open drafts 1 and 2 only.** They are independently useful and have clean comparisons against their original main branches. The seven later proposals have separate review or interface dependencies. No new original-repository PR, issue or comment has been created for this plan. [Proposed text for the two drafts](FIRST_TWO_DRAFTS.md) · [Measured results](RESULTS.md) · [Detailed ownership and overlap audit](UPSTREAM_PLAN.md)

| Order | Original target | Proposed PR | Review evidence and dependency |
|---|---|---|---|
| 1 | [Power-Agent/PowerAgentBench · main](https://github.com/Power-Agent/PowerAgentBench) | Add a paired AC contingency overload decision benchmark | Includes the case contract, reference calculation, budgeted query interface, baselines, scorer, private curator intake and regression replay. Tested on 48 observations. Independent of the MCP tool. [14-file diff](https://github.com/SufianTA/PowerAgentBench/compare/1118954a3816b73cda9c861f3f7f179af090c4fc...3a2ed6b162eaad4bdac1edd1f6849d731e13eb07) · [CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51548481471) |
| 2 | [Power-Agent/PowerMCP · main](https://github.com/Power-Agent/PowerMCP) | Assess a named line’s MVA at both ends after two outages | Adds one discoverable tool, `assess_line_mva_after_outages`, on the existing pandapower server. Includes native row identity, oriented P/Q, explicit unavailable results and stdio tests. Independent of the benchmark. [Four-file diff](https://github.com/SufianTA/PowerMCP/compare/56279001264d8c589d9ee57e422ed19e64b4a8b5...a5b863def281881e7d56cb22f41650ade10e06c5) · [CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51546800774) |
| 3 | [Power-Agent/PowerWF · main](https://github.com/Power-Agent/PowerWF) | Compare paired-outage line decisions across two MCP server revisions | After the MCP interface settles. Includes two live client sessions, case and server identities, unavailable results and terminal-level differences. [Seven-file diff](https://github.com/SufianTA/PowerWF/compare/a3c437146e7263a45db940edc5e4c66a4cd170cf...813fe9ff3d4373a6f6740ae2abaf75b42f7a6ad7) · [CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51547759242) |
| 4 | [Power-Agent/PowerSkills · main](https://github.com/Power-Agent/PowerSkills) | Add a two-outage, two-terminal example to the thermal-overload skill | After the MCP tool is available to users. Uses the repository's existing case39, real tool discovery and two illustrative ratings. [Patch and replay](powerskills-upstream/) · [CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51547549702) |
| 5 | [e2nIEE/pandapower · develop](https://github.com/e2nIEE/pandapower/tree/develop) | Select online regulators and preserve source voltage targets | Exercises offline-first generator rows at PV and reference buses. [Patch and tests](converter-upstream/01-online-regulator.patch) |
| 6 | [e2nIEE/pandapower · develop](https://github.com/e2nIEE/pandapower/tree/develop) | Validate actual solved generator active power | A corrupted generator MW reading must fail validation. Includes the corrected reference value for an existing upstream fixture. [Patch and tests](converter-upstream/02-measured-generation.patch) |
| 7 | [e2nIEE/pandapower · develop](https://github.com/e2nIEE/pandapower/tree/develop) | Apply conversion tolerances per physical quantity and terminal | Review alongside the generator validator change. Includes controls on both sides of each threshold. [Patch and tests](converter-upstream/03-validation-units.patch) |
| 8 | [e2nIEE/pandapower · develop](https://github.com/e2nIEE/pandapower/tree/develop) | Preserve out-of-service source branches in impedance and transformer models | Credit the previously merged transformer fix [#3147](https://github.com/e2nIEE/pandapower/pull/3147), verify the target still reproduces the regression, and isolate the additional impedance case. Existing tap-orientation and missing-kV work in #3186 and #3295 have separate scopes. [Patch and tests](converter-upstream/04-branch-service.patch) |
| 9 | [eigenergy/powerio · main](https://github.com/eigenergy/powerio) | Preserve source transformer and terminal identity for generated shunts | Changes a public mapping sidecar. The original project's documented schema/design discussion comes first and requires separate authorization. Source orientation, parallel devices, physical shunts and native serialization are tested. [Patch and replay](powerio-upstream/) · [Converters CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51546549809) |

## What the seven earlier PRs cover

All seven are existing drafts in their original projects. The new benchmark tests a different question: whether a change in dispatch changes the *correct overload decision* for a specified line. [Pinned heads and 280 targeted test passes](seven-drafts.json)

| Original draft | Contribution |
|---|---|
| [PowerAgentBench #20](https://github.com/Power-Agent/PowerAgentBench/pull/20) | Measures the effect of tap adjustments on DC branch flows with dispatch held fixed. |
| [PowerAgentBench #21](https://github.com/Power-Agent/PowerAgentBench/pull/21) | Scores choosing a mitigation plan separately from demonstrating that it clears the violation. |
| [PowerAgentBench #22](https://github.com/Power-Agent/PowerAgentBench/pull/22) | Splits N-2 validation by connectivity so a high screening score cannot hide untested connected contingencies. |
| [PowerAgentBench #24](https://github.com/Power-Agent/PowerAgentBench/pull/24) | Reuses the intact-network flow calculation within a ranking pass. |
| [PowerMCP #171](https://github.com/Power-Agent/PowerMCP/pull/171) | Corrects how the GenX interface groups generation resources. |
| [PowerMCP #172](https://github.com/Power-Agent/PowerMCP/pull/172) | Recompiles the OpenDSS circuit when watched input files change. |
| [PowerWF #8](https://github.com/Power-Agent/PowerWF/pull/8) | Preserves the earlier transient-study readings when the comparator reuses mutable metrics. |

## Submission procedure

Before opening each authorized draft, compare the candidate with the then-current original base, check for new overlapping work, and rerun the affected suites if the base has moved. Each PR body should give one reproducible command, the observed baseline and candidate result, the scope of the change, and its remaining limitations. Keep research ledgers, experimental workflows and historical releases on their pinned contributor revisions. Link them from the PR body.

PowerArena documents a maintainer intake for hosting an additional solver. A public original harness repository and contribution base for that intake have not been established. The adapter, runnable tests and verified hosted measurements are available separately. Any outreach, onboarding, or change to a hosted account would require a separate decision. [Adapter test](https://github.com/SufianTA/PowerAgentBench/actions/runs/51547221300) · [PowerArena intake](https://powerarena.dev/about/#adapter-review)
