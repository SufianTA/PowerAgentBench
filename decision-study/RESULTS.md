# Paired AC overload decisions
December 24, 2026 · Contributor-fork qualification

After the same two line outages, can an agent tell whether redispatch pushed a particular line above its MVA rating? On a released 14-bus example the line moved from 58.29 to 71.02 MVA against a 65 MVA rating. Reordering the generator rows at the second dispatch left the answer unchanged. This gives the evaluator a way to distinguish sensitivity to the actual operating point from sensitivity to a file's layout.

## Measured decisions

Each panel contains eight groups of three observations. Four groups change the correct verdict under redispatch, four keep it stable, and each includes a generator-order control. Development uses case14 and case30. Public evaluation uses case57 and case118. Fixed and DC methods use zero evaluator AC inspections. The budgeted baseline and frozen participant each used eight per panel.

| Method | Correct on development | Correct on public evaluation | Both sides of changed pairs correct on evaluation | Missed overloads on evaluation | False alarms on evaluation |
|---|---:|---:|---:|---:|---:|
| Always predict clear | 12/24 | 12/24 | 0/4 | 12 | 0 |
| DC on the intact grid | 12/24 | 12/24 | 0/4 | 12 | 0 |
| DC after both outages | 22/24 | 21/24 | 3/4 | 2 | 1 |
| Post-outage DC plus budgeted AC checks | 24/24 | 24/24 | 4/4 | 0 | 0 |
| Frozen AI-authored executable policy | 24/24 | 23/24 | 3/4 | 0 | 1 |

The frozen policy's false alarm was on case118. It predicted every overload and got all eight reordered pairs correct on evaluation. An empty submission scored zero on both panels, with all 24 answers marked missing in each. The harness records its own solver queries. Independently controlled deployment would be needed to account for all computations a participant can perform. [Policy and scores](participant/) · [Protocol freeze](https://github.com/SufianTA/PowerAgentBench/commit/94122531aacf6810716074c7a20e1b903b39d41e) · [Benchmark and baseline replay](https://github.com/SufianTA/PowerAgentBench/tree/3a2ed6b162eaad4bdac1edd1f6849d731e13eb07/benchmarks/steady/contingency_overload_decision)

## Reproduction and tool tests

All 45 jobs listed in the [qualification manifest](ci/qualification.json) passed. Six of those jobs each applied a portable candidate to a fresh original checkout and compared the full resulting Git tree to the tested tree. [Source restoration](https://github.com/SufianTA/PowerAgentBench/actions/runs/51551585496)

| Check | Measured outcome |
|---|---|
| Independent executable AC calculation | Native MATPOWER reproduced 48/48 decisions. The maximum absolute difference across the four signed terminal P/Q readings was 7.04 × 10⁻¹³ MW or MVAr, against 10⁻⁴ tolerance. The receiving end had the larger apparent power on 31/48. The smallest distance to the stated threshold was 2.274 MVA. [Case ledger](native/native-summary.json) · [Native CI and malformed-receipt checks](https://github.com/SufianTA/PowerAgentBench/actions/runs/51549906050) |
| Installed PowerMCP through stdio | Agreed on the decision and all four signed terminal values within tolerance for all 24 convertible cases. The maximum absolute terminal difference was 1.261 × 10⁻⁷ MW or MVAr on both Windows and Linux, rounded. Source cases 14 and 57 have missing nominal bus kV for the converter. All 24 affected rows carry that reason in the ledger. [Windows ledger](crossover/measurements.json) · [Linux ledger](ci/linux-installed-tool.json) · [Wheel and participant replay](https://github.com/SufianTA/PowerAgentBench/actions/runs/51548591302) |
| PowerAgentBench | The new task passed 20 tests and 51 subtests locally and on Linux with Python 3.11 and 3.12, the published baseline scores replayed, and the repository validator accepted all seven benchmark schemas. Independent curator intake qualifies both dispatches and the reorder against source constraints and both line ends. A failed intake writes neither the public inputs nor the private answer key. [Fork CI at the proposed head](https://github.com/SufianTA/PowerAgentBench/actions/runs/51548481471) |
| PowerMCP | A real client discovered and invoked the tool. The Linux source suite recorded 1,150 passes, 25 skips and 1,806 passed subtests. [PowerMCP qualification](https://github.com/SufianTA/PowerAgentBench/actions/runs/51546800774) |
| PowerWF | Two independent client sessions on the candidate measured 12.22401548 MVA against 10 MVA. With original main as the first server, that server reported an unknown tool. The workflow preserved that result, the candidate overload, and the comparison status `unassessed`. The workflow suite passed 32 tests and 17 subtests. [Real two-revision CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51547759242) |
| PowerSkills | With the real 39-bus fixture and two outages, the monitored line reached 59.3967 MVA. The sending end alone was 45.7775 MVA, enough to reverse the verdict at the illustrative 50 MVA rating. The 65 MVA control cleared. [Windows readings](powerskills-upstream/windows-stdio.json) · [Linux stdio replay](https://github.com/SufianTA/PowerAgentBench/actions/runs/51547549702) |
| Native converters | The four pandapower slices exposed 13 failing and five passing new tests on stock. The combined importer run passed 54 tests, with one pre-existing expected failure. In a separate run of the general unit suite, all 18 additions passed and none of the 2,158 existing tests lost a pass. [Test-by-test comparison](ci/converter-general.json) · [Stock and patched runs](https://github.com/SufianTA/PowerAgentBench/actions/runs/51550070941). The PowerIO candidate passed format, clippy, native Rust and C API checks. [Nine qualification jobs](https://github.com/SufianTA/PowerAgentBench/actions/runs/51550342372) |
| The seven existing drafts | Their seven pinned heads passed 280 targeted tests across PowerAgentBench, PowerMCP and PowerWF. [Head-by-head records](seven-drafts.json) · [CI run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51545505927) |

The broader pandapower run used Python 3.12 and the original general-suite exclusions for OPF and network-schema tests. The patched run reported 2,032 ordinary passes, 115 skipped, 26 expected failures and three unexpected passes. One existing expected-failure test on a stacked voltage-source converter passed on the patched run. This single observation cannot establish causation. The comparison covers every common test and lists each added or changed test outcome.

## Scope of the evidence

These 48 observations come from four selected model networks, with deliberately chosen ratings and a basic static AC profile. The project measures the largest apparent power at either end of one named line. It does not measure whole-grid clearance, dynamics or real-world incident rates. The two public evaluation networks and the participant are available to the evaluator. Estimating generalization requires a future trial with a separate curator, unreleased networks and an independently operated participant. The private-suite command, admission checks and score contract are available now.

The earlier PowerArena experiment used installed MATPOWER and pandapower on five public jobs. Both engines gave the reference-bus pair consistent physical results and the common-target pair 1.0316407745 pu with A/B at 5/40 MVAr. RTS-73 reproduced the submitted solved operating point in zero iterations. The hosted record, limitations and original release stay at their measured revisions. The contributor solver and its adapter have a separate repeatable container qualification. [Hosted measurements](https://github.com/SufianTA/PowerAgentBench/blob/a1660a1f101875d5acde122952d3e4318f47859b/gridwork-acpf/research/generalization/arena_hosted/2026-12-23-reference-capability/MEASUREMENTS.md) · [Adapter intake checks](https://github.com/SufianTA/PowerAgentBench/actions/runs/51547221300)

[Review the proposed upstream destinations](APPROVAL.md)
