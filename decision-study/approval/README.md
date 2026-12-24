# PowerGrid upstream approval plan

December 24, 2026. Ten review previews are open on SufianTA’s forks. Seven correspond to existing upstream drafts and three represent proposed new upstream submissions. The pandapower preview carries the original-project commit in a Git bundle and a readable patch, as requested. All seven upstream drafts continue to use their original heads. No upstream submissions or maintainer outreach took place.

## Three new submissions

| Order | Original target | Candidate | What a maintainer can reproduce |
|---|---|---|---|
| 1 | `e2nIEE/pandapower:develop` | [Tolerance fix and readable patch](https://github.com/SufianTA/PowerAgentBench/pull/5) · `619eed78` | A 0.5 MW receiving-end discrepancy passes with a 1 MW tolerance even when MVAr has a tighter limit. A 2 MW discrepancy fails. The production change maps each configured quantity to its own columns. Eight of ten new cases failed on stock, all ten pass on the fix. |
| 2 | `Power-Agent/PowerMCP:main` | [Both-terminal measurement](https://github.com/SufianTA/PowerMCP/pull/3) · `482e586d` | On a published 32 MVA line, the installed server measures 31.701 and 32.587 MVA across two outage pairs. The README includes the worked example. Credit the topology-aware N-2 screening in upstream change 156. |
| 3 | `Power-Agent/PowerAgentBench:main` | [Paired benchmark](https://github.com/SufianTA/PowerAgentBench/pull/6) · `09d30963` | The two directional counterexamples expose either single-terminal shortcut. The scorer separately accounts for clear, overload, abstain and omitted responses on numerically unavailable rows, without grading them as errors. |

The benchmark tests the physical and scoring decisions being asked. In the seven-family synthetic holdout plain DC and both frozen AI-authored programs agreed on all 360 observed labels. Source-rated redispatches supplied no reversals. Neither result establishes superior AI performance. The original generator-MW validation proposal is excluded because upstream already has [PR 3412](https://github.com/e2nIEE/pandapower/pull/3412). The earlier standalone PowerSkills proposal is covered by the MCP worked example. The PowerWF comparison, regulator convention, branch-status follow-up and PowerIO schema proposal remain outside this submission batch.

## Seven existing drafts

| Upstream draft | Fork preview | Proposed upstream action |
|---|---|---|
| [PowerAgentBench 20](https://github.com/Power-Agent/PowerAgentBench/pull/20) | [Ranking evidence](https://github.com/SufianTA/PowerAgentBench/pull/1) | Description only. Across 562 connected outage pairs at one case39 dispatch, the effective-reactance model recovered 20 of 20 PyPSA targets and the raw-reactance model recovered 18. |
| [PowerAgentBench 21](https://github.com/Power-Agent/PowerAgentBench/pull/21) | [Clearance correction](https://github.com/SufianTA/PowerAgentBench/pull/2) | Advance the PR source to `899017f3` and use the staged description. Per-state clearance and its list of failures now agree at the tolerance boundary. The original continuous plan ranking is preserved. |
| [PowerAgentBench 22](https://github.com/Power-Agent/PowerAgentBench/pull/22) | [Tie-aware reporting](https://github.com/SufianTA/PowerAgentBench/pull/3) | Advance the PR source to `05dd5ca4` and use the staged description. Report the possible hit range. The RTS-24 imbalance method’s global result ranges from 3 to 20, while its connected-target result is zero under every tie ordering and the hybrid’s is 14. |
| [PowerAgentBench 24](https://github.com/Power-Agent/PowerAgentBench/pull/24) | [Timing evidence](https://github.com/SufianTA/PowerAgentBench/pull/4) | Description only. Two four-dispatch Linux runs found end-to-end speedups of 1.26× and 1.37×. Search alone was 30.51× and 32.87× faster. Outputs agreed exactly. |
| [PowerMCP 171](https://github.com/Power-Agent/PowerMCP/pull/171) | [GenX header correction](https://github.com/SufianTA/PowerMCP/pull/1) | Advance the PR source to `ef1cbf49` and use the staged description. Repeated zone headers survive empty and whitespace-only leading lines. Nine chart calls over the actual MCP interface verified equivalent input produces identical plots. The 799.79 MW classification discrepancy arose under deliberately repeated gas aliases. |
| [PowerMCP 172](https://github.com/Power-Agent/PowerMCP/pull/172) | [Native OpenDSS evidence](https://github.com/SufianTA/PowerMCP/pull/2) | Description only. The Windows and Linux native servers registered the same voltage change from 0.983473 to 0.959583 pu, blocked the stale solve and matched a fresh compile after restoration. |
| [PowerWF 8](https://github.com/Power-Agent/PowerWF/pull/8) | [Report retention evidence](https://github.com/SufianTA/PowerWF/pull/1) | Description only. Two synthetic oscillator studies using a shared buffer reproduced a first report changing from 0.002409 to 0.009636 rad on stock. The candidate retained both original values. |

## Reproduction and scope

The benchmark uses SciPy 1.15.3, pandapower develop requires SciPy 1.18 on Python 3.12 and pandas 3, and PowerMCP holds pandas below 3. The joint test installed each project with its declared dependencies, validated 12 public case30 inputs with the patched native converter, sent those inputs through the installed MCP server, and scored predictions through the benchmark CLI. All six clear cases and six overloads agreed. Both changed-dispatch pairs and all four reordered pairs were correct. The largest apparent-power discrepancy was 3.33 × 10⁻⁸ MVA (rounded up). [Cross-project workflow and artifact](https://github.com/SufianTA/PowerAgentBench/actions/runs/51647547484)

| Verification | Outcome |
|---|---|
| [Standalone pandapower full collection](https://github.com/SufianTA/PowerAgentBench/actions/runs/51647341717) | 31,553 original identities compared on Linux. All 10 new tests passed, every former pass was retained, and there were zero failures or errors on either revision. JUnit recorded 31,305 passes on stock and 31,315 passes on the candidate, including unexpected passes. Both arms had 248 skipped/expected-failure entries. |
| [Native converter on additional platforms](https://github.com/SufianTA/PowerAgentBench/actions/runs/51648692343) | 46 passes and one existing expected failure on the affected importer suite in each environment: Windows Python 3.12 and Linux 3.11, 3.13 and 3.14. The full-collection run includes Linux 3.12. |
| [PowerMCP project tests](https://github.com/SufianTA/PowerAgentBench/actions/runs/51646967844) | Each isolated candidate passed the original command on Python 3.11–3.14. The integrated suite on current upstream with the GenX, OpenDSS and monitored-line contributions passed 1,180 tests and 1,806 subtests with 25 skips. |
| [Benchmark repository matrix](https://github.com/SufianTA/PowerAgentBench/actions/runs/51646297808) and [MATPOWER](https://github.com/SufianTA/PowerAgentBench/actions/runs/51646424151) | All 11 repository jobs passed. Native MATPOWER matched all 78 outcomes across public-source observations and directional controls. On nine unavailable observations, the scorer distinguished nine assertions of clearance from nine abstentions. |
| [Five benchmark changes combined and PowerWF](https://github.com/SufianTA/PowerAgentBench/actions/runs/51647818107) | All five cleanly applied to the same upstream benchmark tree. N-1 passed 51 tests, N-2 passed 34 and eight subtests, and the paired benchmark passed 23 and 51 subtests plus its replay. Both ranking CLIs ran. PowerWF passed 27 snapshot tests, 14 contingency tests and 36 transient workflow tests. |
| [Existing benchmark corrections](https://github.com/SufianTA/PowerAgentBench/actions/runs/51646333870) and [four evidence-only replays](https://github.com/SufianTA/PowerAgentBench/actions/runs/51646543256) | The earlier drafts reproduced their threshold and cutoff issues. Candidate suites, original operating-point replays, native Windows/Linux OpenDSS and the report retention controls passed. |


## After approval

1. Recheck all seven original draft heads and descriptions and all three target branches before publishing. Preserve any intervening maintainer changes. The [manifest](manifest.json) records the staged bases and heads.
2. Fast-forward only the three existing PR source branches listed above after comparing their current heads with the recorded originals. Apply the seven staged descriptions to the corresponding existing PRs. Keep their present draft status.
3. Submit the three new changes as independent draft PRs, in the order listed. For pandapower, create or connect the user's GitHub fork when ready, restore the immutable `619eed789374c18dedd223a9894720b8ae8ad962` commit from the bundle there, and target upstream `develop`. The carrier PR itself is solely a fork review tool.
4. Verify the target, base, head, diff and draft status on GitHub and return the upstream links. Merging, marking ready for review, contacting maintainers, or publishing the other proposed changes is outside this approval.

The fork previews contain the proposed maintainer-facing descriptions. Their numbers differ from the original-project PR numbers.
