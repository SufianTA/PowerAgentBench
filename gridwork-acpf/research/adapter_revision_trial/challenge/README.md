# Independent AC adapter revision challenge

The PowerGrid HTTP auditor matched all 20 predeclared outcomes on a manufactured AC grid. Seven revisions were physically consistent, ten contained a report or control error, and three lacked sufficient identity or control information. All response codes, submitted-body digests, and the three predeclared bus witnesses matched. These are controlled adapter behaviors on one physical network. They cannot estimate field error rates or establish correctness on other networks.

[Original study contract](manifest.json) · [First-run HTTP receipts](baseline-receipts.json) · [First CI run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51277736439)

## Independence and chronology

The challenge author read the published request and response contracts and froze the twenty scenarios and verdicts at commit `ff98af87a17dfc7591f3d371beb77bd5ff61a126` before exercising the service or examining its implementation. The client at `e095c614a4e1e8e59a9cf4257513f3e7671eecef` implements those scenarios. The first run started the service in a separate checkout at `2dc6b39608b7f18c47fadf83f1f0fa6696f9c941`. Each request went through the actual HTTP handler. The raw record preserves all twenty responses, including indeterminate reasons.

The analytic fixture specifies three energized bus phasors and one out-of-service bus. The first two branches connect the same buses with different impedances. One includes a non-unity tap and an eight-degree phase shift. A third branch supplies a PQ load. An offline fourth branch must return zero at both terminals. The two online PV generators have separate finite capability ranges. An offline generator at the same bus carries a conflicting target and spare reactive capability. All named powers are in native MW or MVAr, on a 137.5 MVA base for the nominal case.

For a branch with from and to phasors `Vf, Vt`, complex tap `a`, series impedance `z` and total susceptance `b`, the analytic client evaluates `I = (Vf/a − Vt)/z`. The terminal currents entering the device are `(I + j b Vf/(2a))/conj(a)` and `−I + j b Vt/2`. Each complex terminal power is the system base times terminal voltage times conjugate terminal current. The generator injections and PQ demand follow from bus balance. The client verifies series loss and shunt charging branch by branch.

A separate pinned PYPOWER 5.1.19 Newton solver independently recovered the original inputs' states from two fresh guesses on both the nominal and double-base cases. Across four converged solves the largest absolute discrepancies were 4.45e−16 pu in voltage magnitude, 3.40e−13 MVA in aggregate bus generation and 3.53e−13 MVA in terminal power (upper bounds after rounding). This checks the manufactured state used by the mutations. The deliberately inconsistent variants were assessed against the published contract.

[Independent solver outputs](independent-reference.json) · [Reference CI run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51278031751)

## What the paired trials distinguished

| Cases | Revision | First-run outcomes |
| --- | --- | --- |
| A01–A04 | Exact state, reordered bus rows, wrapped angles, doubled per-unit base | Four accepted |
| A05–A06 | Keep upper reactive limit active. Move measured voltage from below to above its target | Accepted below. Inconsistent above, bus 901, distance 0.012 pu |
| A07–A08 | Same exact state 13.75 MVAr above available upper capability. Change basic to limited-control profile | Basic accepted. Limited inconsistent, bus 901, 0.100 pu |
| A09–A10 | Add unlimited upper capability with voltage below target, or give the online units conflicting targets | Inconsistent at bus 901, 0.012 pu. Indeterminate for conflicting targets |
| A11–A12 | Omit one bus or duplicate its identifier | Both indeterminate with HTTP 422 |
| A13 | Exchange both sets of terminal reports for two parallel circuits | Inconsistent. Nodal residual 2.07e−16 pu, terminal residual 1.18305 pu |
| A14–A16 | Receiving-end reactive sign reversal, offline branch leakage, omission of source phase shift | Three inconsistent. Maximum terminal errors 0.24765, 0.01000 and 0.76041 pu |
| A17–A18 | Report fictitious generation at the PQ bus, or rotate every voltage angle by seven degrees | Inconsistent with 0.100 pu generation error, or 0.122173 rad slack-angle error |
| A19–A20 | Add 0.5 or 2 times the tolerance to the same receiving-end reactive report | Accepted at 0.5 times, inconsistent at 2 times |

## Repaired-service regression check

The unchanged client replayed the 20 frozen requests against service commit `c713b8196995238f1b4d701a84daa15c2115e1b0` after its DC-extension handling changed. All 20 outcomes, HTTP codes, request digests, and complete JSON response objects were identical to the first run. This comparison measures preservation of the AC-only behaviors in this fixture.

[Post-repair HTTP receipts](postrepair-receipts.json) · [Post-repair CI run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51278288893)

## Reproduce

Keep the challenge checkout and the product checkout separate. From the challenge repository root, run the following with Python 3.12. The second checkout at `../baseline` should point to the exact product commit shown above.

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3
python gridwork-acpf/research/adapter_revision_trial/challenge/challenge.py \
  --server-dir ../baseline/gridwork-acpf --product-sha 2dc6b39608b7f18c47fadf83f1f0fa6696f9c941 \
  --out challenge-results.json
```

The client exits nonzero on any discrepancy and writes the raw responses. To use an already running local service, replace `--server-dir` with `--url http://127.0.0.1:8765` and identify its revision with `--product-sha`. The challenge client uses the standard library. Only the local service needs its numerical dependencies.

Run the independent reference check in a separate Python 3.12 environment.

```sh
python -m pip install numpy==1.26.4 scipy==1.13.1 PYPOWER==5.1.19
python gridwork-acpf/research/adapter_revision_trial/challenge/verify_reference.py --out reference.json
```

A refutation on this trial would be a physically equivalent report that fails, an illegal report or control state admitted, an unsupported report misclassified as decidable, or the wrong predeclared witness. The test does not sample utility conditions, vendor release histories, switching controls, device failure prediction, or the PowerArena hosted service.
