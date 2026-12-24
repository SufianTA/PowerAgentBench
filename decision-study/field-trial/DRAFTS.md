# Proposed first submissions

The [fork approval plan](../approval/README.md) supersedes this earlier assessment. Upstream PR 3412 already covers measured generator MW. The standalone converter submission now addresses quantity-specific tolerances.

Prepare drafts in the original repositories only after Sufian approves the submission. The three items can be reviewed independently. Six original base branches and the heads of the seven earlier drafts were [rechecked](repository-status.json). Recheck the original base again immediately before submission.

## 1. Power-Agent/PowerAgentBench

**Add paired AC overload decisions with two-terminal regression controls**

This task asks whether a change in dispatch changes a named line's overload status following two outages. A second copy of the changed case reorders generator records to test whether the method is sensitive to file representation. A participant sees the model, the explicit rating and a limited budget of exact AC observations. The scorer reports missed overloads, false alarms, abstentions, correct decisions on both sides of changed pairs and ordering controls.

The first 48 public observations could be scored perfectly by inspecting exact AC flow at either end alone. The additional directional diagnostics make that error observable. A 39-bus case measures 45.78 and 59.40 MVA at a 50 MVA teaching rating. The 14-bus counterexample measures 71.98 and 69.93 MVA at a 71 MVA teaching rating. Each diagnostic includes both-clear and both-overloaded controls. Report these separately from the redispatch score.

From `benchmarks/steady/contingency_overload_decision`, install the requirements, run `python -m pytest -q` and `python replay.py --check baseline_summary.json --out public-replay`. From the repository root run `python tools/validate_benchmarks.py`. The independent native reference and additional source-rated results are in the qualification packet. This benchmark addresses one named static thermal constraint. An independent human-held trial is pending.

[Original-base to candidate diff](https://github.com/SufianTA/PowerAgentBench/compare/1118954a3816b73cda9c861f3f7f179af090c4fc...f5352a38dd26ddd84655dfcb17e57228f721fb00) · [Benchmark CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51555471660) · [Public source-rating and MATPOWER replay](https://github.com/SufianTA/PowerAgentBench/actions/runs/51555899740)

## 2. Power-Agent/PowerMCP

**Assess both ends of one surviving line after a specified pair of outages**

The tool accepts the loaded native pandapower model, two outage line IDs, a monitored line ID and an explicit MVA limit. It solves the requested configuration on a private copy, returns oriented P/Q and apparent power at each terminal, and distinguishes unavailable assessments from clearances. The refreshed candidate ignores an offline spare source when checking for a unique energized balancing source.

On a source-rated 32 MVA line, two working server versions produced 31.701 and 32.587 MVA on different contingencies and agreed with a source AC calculation within 2.67e-7 MW or MVAr per component. Adding an offline spare had incorrectly blocked the latter assessment in the previous candidate. A separate RTS-24 experiment identified a discrepancy in a released converter, already resolved on its original upstream development branch. Record converter provenance when comparing source imports.

From a fresh Python 3.12 environment, run `python -m pip install -e . pytest pytest-asyncio` and `python -m pytest -q tests/test_pandapower_line_mva.py`. The full Linux project run recorded 1,152 passes, 25 skips, and 1,806 passed subtests. Inspect both the source-rated positive control and the unavailable cases.

[Original-base to candidate diff](https://github.com/SufianTA/PowerMCP/compare/56279001264d8c589d9ee57e422ed19e64b4a8b5...dafb6cb79f823452cbc9735933bf81faf203ad8e) · [Full suite](https://github.com/SufianTA/PowerAgentBench/actions/runs/51558882897) · [Real installed-server replays](https://github.com/SufianTA/PowerAgentBench/actions/runs/51556411236)

## 3. e2nIEE/pandapower

**Validate measured generator active power on PPC conversion**

The original public validator populated its measured generator-MW array from the reference array. Altering a solved non-slack generator's active output by 1 MW therefore passed validation. The candidate reads solved MW from the converted network. The same perturbation now fails. A paired MVAr perturbation checks the pre-existing reactive-power behavior. The patch also derives the existing nine-bus fixture's expected active generation from solved bus voltages and nodal admittance.

The isolated original-base patch includes native tests. Apply the patch to develop at `9860f086ccfa9b3a578b5a7c5c6a536e832fa183` and follow the exact importer commands in the isolated workflow. The measured-MW slice recorded 40 passes with one pre-existing expected failure. Its correctness is independent of the separate policy for conflicting regulator setpoints.

[Portable candidate patch](https://github.com/SufianTA/PowerAgentBench/blob/12cab06c07188bbeee66ab984158ee8d93b245d7/decision-study/converter-review-candidates-v2/06-measured-generation.patch) · [Native tests on stock and candidate](https://github.com/SufianTA/PowerAgentBench/actions/runs/51555720739) · [Isolated patch reapplication](https://github.com/SufianTA/PowerAgentBench/actions/runs/51556134962)
