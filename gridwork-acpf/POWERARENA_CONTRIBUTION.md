# A maintained contribution to PowerArena

PowerArena already explains why several solvers disagree. A practical contribution is to turn those explanations into cases that an adapter maintainer can run before submitting a new version. The first acceptance criterion is concrete: a second person should be able to pass one small input through their own adapter and find which exported quantity accounts for a discrepancy. A longer-term milestone is to repeat this check when an adapter or input converter changes.

## What was already in PowerGrid

The previous PowerGrid Engineering Lab already implemented a polar PV/PQ power flow with clamp and release, a separately formulated rectangular SciPy check of voltage and reactive limits, discrete shunt studies, a Tellegen-versus-SciPy dispatch comparison, SQLite study replay, an API, an SDK and 11 MCP tools. Its public reviewer replayed recorded measurements, while its private runner computed new ones. The additions here are the versioned PowerArena v1 export and public comparison, the portable interface for new studies, the release-to-release audit, and executable diagnoses using published outputs and independently computed expected answers.

## Where this work fits

| Project | What its public project already covers | What PowerGrid adds in this branch |
| --- | --- | --- |
| [PowerIO](https://github.com/eigenergy/powerio) and [Tellegen](https://github.com/eigenergy/tellegen) | Under the eigenergy organization, PowerIO converts and represents networks, and Tellegen solves and visualizes network studies. | The small fixture can be run before and after conversion. It identifies which reported quantities still refer to the original circuit. |
| [PowerArena](https://powerarena.dev/about/) | Runs fixed analysis profiles, verifies solutions, compares simulator outputs, publishes settings, notes and downloadable results. Its methodology describes direct-reader comparison as a conversion check. | A replayable census, element-level diagnostics, equivalent-input fixtures, a two-bus analytic answer, and controlled experiments on divergent outputs. |
| [PowerAgentBench](https://github.com/Power-Agent/PowerAgentBench) | Measures agent decisions in multi-step steady-state and dynamic tasks with defined observations, actions and scoring. | A potential future source of labeled cases in which a decision depends on whether a model output can be trusted. No new agent benchmark has been accepted. |
| [PowerMCP](https://github.com/Power-Agent/PowerMCP) and [PowerSkills](https://github.com/Power-Agent/PowerSkills) | Provide simulator access and instructions for running power-system tasks. | The fixture and independent expected answer can validate output from a tool called by an agent. |
| [PowerWF](https://github.com/Power-Agent/PowerWF/tree/main/cross_engine_validation) | Provides executable study workflows, including cross-engine comparisons. | A failed comparison now has a specific element, a reproducible test and an electrical equation to investigate. |
| [PowerFM](https://github.com/Power-Agent/PowerFM) | Maintains and collects foundation-model projects. | A later application is grading predicted steady-state outputs against the same case semantics. The tests here grade power-flow outputs. |

## Evidence an outside maintainer can use today

| Question | What has been demonstrated |
| --- | --- |
| How large is the audit? | Four input grids, 14 solvers and 84 published case/profile/solver bundles. Remove eight MATPOWER self-comparisons and 65 of 76 agree with the published same-profile MATPOWER outputs at 1e−4 pu or radians. There are four differences on IEEE 118 and seven on ACTIVSg2000. The [release workflow](https://github.com/SufianTA/PowerAgentBench/actions/runs/51264113372) downloaded the data again and detected zero changes against the reviewed snapshot. |
| Does a 30-degree shift change the physical answer? | For the PyPSA IEEE 118 basic run, all 118 absolute angles differ. Referencing both solutions to slack bus 69 clears all 118. All 186 branch-angle differences agree within 1.67e−15 radians. The [test and its negative control](conformance/forensics/README.md) distinguish a change of reference from an error at one bus. The platform already documents the shift. |
| Do transformer terminal outputs use the same convention? | A [two-bus fixture](conformance/forensics/) has two physically identical charged circuits differing only in how the unity tap is encoded. Its analytic answer specifies both ends of both circuits. On five published tables the observed effect is consistent with excluding terminal charging on specific circuits. Accounting for it closes the affected bus balances. Direct pandapower 3.3.2 passed eight variants. Through the pinned PowerIO 0.12.5 exporter, one explicit-unity transformer emitted two auxiliary shunts. Restoring their signed solved powers to their respective terminals recovered the analytic powers within 1.39e−15 pu in three trials. The [native and conversion receipts](conformance/forensics/powerio-pandapower.json) identify the stages tested. The [platform's pandapower note](https://powerarena.dev/solvers/pandapower/) already describes conversion of charging to bus shunts. |
| Can a control choice generate a substantially different grid solution? | In the [Texas study](conformance/texas/README.md), permanently fixing a regulator at its first reactive limit and permitting release produce the two principal solution families. Starting from the exact 195 fixed controls, permitting release reduces the largest reconstructed branch-terminal discrepancy with MATPOWER from 1.223 pu to 6.92e−13 pu. Secondary residuals remain for specific outputs, especially Sienna. |
| Can another engine participate? | The [standalone grader](conformance/README.md) checks bus relabeling, branch reordering, common angle shifts and splitting a parallel circuit. Two independently run engines passed 24 comparisons on three grids and the grader detected ten deliberately corrupted outputs. |
| Can engineers run a study? | The [desktop and local-service application](system/README.md) runs load sweeps and fixed-shunt interventions under two reactive-control profiles. It provides paired numerical results, element IDs and export. |

## Code for adapter authors

The [source-terminal projection utility](conformance/charging/README.md) consumes signed native branch results, shunt results and explicit attribution to the source circuit and end. It retains the native rows and preserves physical bus shunts as separate devices. When several circuits share a bus, the source circuit ID resolves which one owns the auxiliary shunt. Missing or duplicate ownership fails the operation.

On the public fixture, the two restored reactive contributions are −6.3654 and −5.8806 MVAr. The [regression run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51265118890) includes a swapped circuit order, an all-line control and a deliberately wrong allocation. These tests complement the larger public result comparisons.

### A small upstream change

The [PowerIO v0.12.5 patch](conformance/charging/powerio-v0.12.5-terminal-ownership.patch) records source circuit and endpoint ownership at the moment each auxiliary shunt is created. This permits independent reconstruction when two converted transformers share a pair of buses. An [upstream-source build](https://github.com/SufianTA/PowerAgentBench/actions/runs/51265862556) applies the patch to the pinned release and runs the actual Rust writer. The regression uses two distinct parallel transformers, reversed nominal voltage order, four generated shunts and one physical shunt. The physical shunt remains separate. A [comparison with the unmodified exporter](conformance/charging/native-parity.json) confirms that all 7,374 native JSON bytes, warnings and pre-existing identity fields are identical for this fixture. A [downstream verification](https://github.com/SufianTA/PowerAgentBench/actions/runs/51266204082) consumed the actual exporter map. At prescribed phasors, using the correct circuit ownership reduced the worst source-terminal error from 6.3654 to 2.84e−14 MW/MVAr. Assigning the same shunts to the wrong parallel transformer left an error of 2.1218. The [reviewer instructions](conformance/charging/POWERIO_PATCH.md) include the patch, test and map.

## First contribution to seek adoption for

1. Deliver the two-bus fixture, its analytic expected values, the input hash, the converter and solver versions, and native plus normalized branch outputs as one reviewable unit. Use the published official adapter notes as prior work.
2. Ask one adapter maintainer to run the fixture through their normal conversion, solve and export path. Accept the result when the reviewer can identify both terminal powers for each source circuit and reconstruct nodal balance. Distinguish native element reporting from reporting in the source input convention.
3. Attach this test to one adapter's release checks and rerun it once on an independently selected revision. Retain both raw values and physical-equivalence checks. The existing release diff separates case identity, comparison result and bundle changes. A changed input hash requires a person to review it before an automatic comparison proceeds.
4. Extend to the Texas control case after one adapter adopts the small test. Record its switching policy, regulated setpoints, PV limit failures, numerical budget, and first divergent bus. For a future agent benchmark, first propose observations, actions and scoring under the [PowerAgentBench contribution guide](https://github.com/Power-Agent/PowerAgentBench/blob/main/CONTRIBUTING.md).

PowerArena's [public case runner](https://powerarena.dev/upload/) takes a case and an installed solver selection. Its [terms](https://powerarena.dev/terms/) specify that custom jobs use open-source solvers and remain outside the canonical benchmark. Custom job result URLs are access links and expire after 30 days. The [maintainer-review procedure](https://powerarena.dev/about/#adapter-review) requests the adapter revision and versioned settings for each problem. The independent Gridwork solver has reproduced eight published MATPOWER outputs. The official two-commercial-reference verdict and a solver listing require the platform team.

## Seven existing upstream draft pull requests

| Repository | Draft | Subject |
| --- | --- | --- |
| PowerAgentBench | [#20](https://github.com/Power-Agent/PowerAgentBench/pull/20) | Compare tap-adjusted and raw reactance in N−2 ranking. |
| PowerAgentBench | [#21](https://github.com/Power-Agent/PowerAgentBench/pull/21) | Score mitigation-plan selection and clearance separately. |
| PowerAgentBench | [#22](https://github.com/Power-Agent/PowerAgentBench/pull/22) | Report connected and islanding N−2 outages separately. |
| PowerAgentBench | [#24](https://github.com/Power-Agent/PowerAgentBench/pull/24) | Reuse the intact power flow within a ranking pass. |
| PowerMCP | [#171](https://github.com/Power-Agent/PowerMCP/pull/171) | Align GenX capacity and hourly generation resource groups. |
| PowerMCP | [#172](https://github.com/Power-Agent/PowerMCP/pull/172) | Recheck watched inputs before reusing the OpenDSS circuit. |
| PowerWF | [#8](https://github.com/Power-Agent/PowerWF/pull/8) | Preserve nested comparison metrics in transient reports. |

Status checked on December 22, 2026. These seven changes have existing review threads. The reproducible diagnostics and workspace live on the contributor's fork.
