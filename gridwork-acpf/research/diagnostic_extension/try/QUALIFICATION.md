# Launch qualification and relationship to upstream work

**Status on December 23, 2026.** PowerGrid is available as a public research/developer tool with an anonymous browser trial, an offline package for real compatible exports and a copyable CI integration. The fork owns these releases. PowerArena operates its own runner and admission process. [Try the product](README.md) · [Tagged research release](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-diagnostic-research-v1.0.0) · [Anonymous live-browser test](https://github.com/SufianTA/PowerAgentBench/actions/runs/51417211331) · [Private CI example](../integrate/README.md)

## Relationship to the seven upstream PRs

The team checked live PR state, authorship and changed files. All seven were open drafts; the shipped importer is a separate implementation on SufianTA's fork.

| Upstream PR | Scope and relationship |
| --- | --- |
| [PowerAgentBench #20](https://github.com/Power-Agent/PowerAgentBench/pull/20) | Tests transformer tap treatment in contingency ranking. The shared issue is fidelity to source-model semantics. |
| [PowerAgentBench #21](https://github.com/Power-Agent/PowerAgentBench/pull/21) | Scores mitigation plan choice and clearance separately. A precedent for separating outcomes that answer different questions. |
| [PowerAgentBench #22](https://github.com/Power-Agent/PowerAgentBench/pull/22) | Measures coverage of connected and islanding outages. This showed why a strong aggregate score can miss an entire class of cases. |
| [PowerAgentBench #24](https://github.com/Power-Agent/PowerAgentBench/pull/24) | Reuses the intact power flow within a ranking pass. An efficiency improvement to the benchmark. |
| [PowerMCP #171](https://github.com/Power-Agent/PowerMCP/pull/171) | Aligns GenX resource identities between capacity and hourly generation reports. |
| [PowerMCP #172](https://github.com/Power-Agent/PowerMCP/pull/172) | Checks source inputs before reusing a compiled OpenDSS circuit. |
| [PowerWF #8](https://github.com/Power-Agent/PowerWF/pull/8) | Preserves nested cross-engine metrics in transient reports. The portable importer checks a different format and steady-state analysis. |

## Evidence of impact

The platform already verifies runs, publishes results and documents differences among simulators. The added product lets an adapter maintainer recheck the original uploaded network against each exported terminal value outside the platform, retain the physical witness, and run the same regression on the next adapter revision.

Three previously collected custom archives contained seven solver exports. The original circuit and reported phasors implied 14.5470 MVAr at a branch end where one hosted-verified export reported 20.9124 MVAr. Both results are preserved. The data establish a 6.3654 MVAr convention-sensitive discrepancy on that case. They do not assign a defect to a specific platform or solver. [Measured historical receipts](../arena_bridge/historical-measured.json)

At the launch check the fork showed zero stars and zero downstream forks. Each of the seven research assets had one recorded download at the later check. Release CI itself downloaded every asset for verification. Those counters cannot identify users or demonstrate external use. Benchmarks on designed cases, tests run by agents, and a scripted operator rehearsal are technical evidence. A human field effect remains unmeasured.

The next adoption milestone is one unaffiliated maintainer running the tool against their own versioned export, confirming or rebutting the reported finding with their source model, and retaining a regression check in their normal CI. Record a neutral outcome if the tools agree. To establish time saved, use the registered paired operator study with previously unseen cases, independent grading and actual participants. [Operator protocol](../../lab_program/examination/FOLLOW_ON.md)

## Thirty internal assignments

Thirty AI agents worked in waves under one coordinator on shared infrastructure. The rows identify delivered work or executed checks. Multiple agents exercising a case do not turn it into multiple independent field observations.

| Assignment | Focus | Observed result |
| ---: | --- | --- |
| 01 | Browser and notebook | Shipped an interactive two-bus trial using the actual pinned reviewer. All 13 integer adjustments from −6 through +6 MVAr were tested locally. |
| 02 | Adoption evidence | Inspected the fork, software and research releases, issue mentions and human-study receipt. Public counts do not identify people or installations. |
| 03 | Seven upstream PRs | Read all seven PR records and 29 changed-file entries. They remain open drafts. None bundles or invokes the released importer. |
| 04 | Parallel branch identities | Reordered two CSV rows without changing their IDs. All numerical and decision fields stayed identical to the standalone baseline. |
| 05 | Fresh installation | Both packaged tutorial commands passed under Windows from a fresh directory with spaces and without a custom Python module path. |
| 06 | Input contract | Checked the supported custom ZIP schema, two AC profiles, exact original source bytes, PowerIO version, circuit identity and abstention boundaries. |
| 07 | Portable kit integrity | Recomputed all 14 listed SHA-256 values in the original published kit. The manifest was the only additional file. |
| 08 | Per-unit scaling | Both 100 and 200 MVA clean cases passed. The same +4 MVAr error yielded 0.04 and 0.02 pu. A +8 MVAr error at 200 MVA yielded 0.04 pu. |
| 09 | Input file binding | Changing LF to CRLF alone made the old archive ungradable (exit 3). Rebinding to the new bytes restored a clean pass (exit 0). |
| 10 | Tolerance behavior | On a 100 MVA base, +0.00005 and +0.00010 MVAr passed. +0.00010001 and +0.00020 exceeded the default tolerance. |
| 11 | Mixed solver results | A good solver survived alongside inconsistent and indeterminate solvers. The receipt retained all three decisions and returned exit 3 for the mixed archive. |
| 12 | Multiple generators at one bus | Redistributing −6 MVAr between two generators preserved admission. Changing the total by 1 MVAr failed at the correct bus. Individual dispatch sharing is outside this check. |
| 13 | Matched baseline | Rechecked identifiers for 24/26 exact sets with exact clean references versus simple comparison's 26/26, plus 8/8 versus 0/8 on the designed shared-channel alternate-root stratum. |
| 14 | Human trial scope | The instrument pins v1.0.0 and requires 12 eligible practitioners, independently curated new forms and a blinded scorer. No human timing has been collected. |
| 15 | Native primary evidence | Recounted 36 native converged runs, 18 admissions on PEGASE and 18 French abstentions, and verified the French reference trajectory at all three loads. |
| 16 | Polish counterexample | Recomputed terminal maxima from raw native states. Relaxing one generator's upper bound reduced a 6.63036 MVAr witness to 0.0000147 MVAr and left a separate 1.00622 MVAr discrepancy. |
| 17 | Adopter CI | Shipped a copyable private CI recipe and tested valid, inconsistent, ungradable and wrong-package-digest paths. The example workflow publishes no input or receipt artifacts. |
| 18 | New public circuit | Created a three-bus, 50 MVA radial case from independent complex-current equations. Distributed clean and modified ZIPs, source, oracle, generator and verifier. |
| 19 | PR #22 lineage | Verified that the 151/160 figure was reported across eight operating points of case39. The reported strategy checked zero connected pairs. Its connection to the product is a question about coverage. |
| 20 | Platform boundary | Checked the distinction among the public benchmark’s result tables, custom-case ZIPs, intake of case files and installation of additional solver code. |
| 21 | Accessibility | Found that assistive output omitted the numerical verdict from the live status message. Changed the page to announce the verdict and discrepancy, and exercised that behavior in browser automation. |
| 22 | Python compatibility | Fresh generator and reviewer passed on Windows CPython 3.10.9, 3.11.0, 3.12.10 and 3.13.15. |
| 23 | Historical measurements | Recounted four hosted-verified/source-accepted, one hosted-verified/source-inconsistent, and two hosted-failed/source-inconsistent exports across three archives. All reported convergence. |
| 24 | Output-file preservation | The original released ZIP preserved a pre-existing receipt and binary sentinel. Both attempts returned exit 1 but printed a traceback. |
| 25 | Secondary circuit replay | A separate agent reran the archived three-bus cases. Committed receipts matched exactly. Only one CSV field changed, at the receiving end on branch 24→57. |
| 26 | Notebook execution | Ran all three notebook cells in order from a fresh Python process using the downloaded, digest-checked package. Output matched the saved cells exactly. |
| 27 | Operator workflow replay | Ran the shipped ZIP and all 13 tests. Reproduced the rehearsal receipt, 72 capped scores and 12 paired differences, with zero human participants. |
| 28 | CLI output error handling | Replaced the original traceback with one useful error while retaining exclusive file creation and exit 1. Rebuilt the portable CLI and passed its Ubuntu/Windows regression suite. |
| 29 | Synthetic grid sizes | Ran the actual released CLI 30 times across clean and changed synthetic 32-, 256- and 2,048-bus networks. Every verdict matched the construction. Median 2,048-bus process time on the measured host was 0.774 s clean and 0.749 s changed (five runs per condition). |
| 30 | Comparison with platform verification | Compared the existing platform validation with the downstream use case. The clearest added value is a versioned, local check on the adapter's exported fields and its ability to become a maintainer regression. |

## Reproduce the principal launch checks

- [Public browser source and notebook](README.md) and [deployed endpoint run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51417211331). The public site was also opened interactively and displayed the +4.00 MVAr discrepancy.
- [Three-bus source, clean and changed exports, oracle and measured receipts](../field_examples/radial3/README.md). The second agent reproduced the two archived receipts exactly.
- [Scale trial generator, timing protocol and raw measurements](../scale_trial/README.md). Timings include a fresh CLI process on one host. The synthetic topology family limits extrapolation.
- [Adopter CI code](../integrate/README.md) and [fixture run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51417094423). These were first-party tests of an integration other teams can copy.
- [Improved native CLI](https://github.com/SufianTA/PowerAgentBench/blob/78aaf2a2fde73549c483cacd749bdf262d46b696/gridwork-acpf/research/diagnostic_extension/arena_bridge/README.md) and [cross-platform test](https://github.com/SufianTA/PowerAgentBench/actions/runs/51418296362). The tagged research assets retain their original bytes.
