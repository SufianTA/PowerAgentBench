# Native power-flow control policies under load perturbation

The original French reference-switch discrepancy recurred when all scheduled active and reactive demands moved by either −2% or +2%. A second finite-reference benchmark, PEGASE-89, showed no material discrepancy. A separately registered Polish off-peak test then produced a counterexample. At +2% demand, the native engines disagreed by **6.63036 MVAr on one branch terminal without any reference switch**. Widening the original reference machines did nothing to that disagreement. An intervention on a different generator almost eliminated the original terminal witness, while a disagreement on another branch persisted.

## Experimental design

The primary study contains 36 native solves on RTE and PEGASE. The Polish follow-up adds 18, and the separate post-hoc control experiment adds six. These are 60 planned executions on three published models with nine related demand states. A separate French nominal repeat adds six executions, giving 66 executed states across all runs. The post-hoc Polish baseline and the six additional French nominal states deliberately repeat earlier conditions. All runs converged. Each candidate went through the same pinned HTTP auditor. In the 60-run study it accepted all 18 PEGASE states and returned indeterminate on the other 42, first identifying PV buses with no online machine at French bus 172 and Polish bus 105. Both engines received identical source matrices in every pair.

The basic profile holds bus generator voltages free of Q-limit enforcement. Under native Q-limit enforcement MATPOWER permits a reference change; PowerGrid retains the original reference. The widened treatment changes the online original reference Q range only, to ±10⁷ MVAr. Every scheduled PD and QD is scaled at its source bus while initial voltage, topology, shunts and active dispatch schedules hold fixed. The scalar factors apply to both positive and negative demands. A difference is material when its bus voltage-magnitude maximum exceeds 10⁻⁴ pu **or** its branch terminal P/Q-component maximum exceeds 10⁻³ pu on the system base. All three cases use 100 MVA.

[Primary registration](PROTOCOL.md) · [Secondary headroom-screen registration](SCREEN_PROTOCOL.md) · [Polish follow-up registration](POLISH_PROTOCOL.md) · [Post-hoc controls selected before the intervention solves](POLISH_INTERVENTION.md)

## Native comparisons

Each numeric cell gives **maximum voltage magnitude difference / maximum terminal component difference**, both pu. The MATPOWER reference trajectory in the last column uses original source-bus identifiers from native verbose output. These values compare the two native state vectors even when the shared auditor abstains on the input.

| Published model | Demand | Basic V / terminal | Q limits V / terminal | Widen original ref V / terminal | Original Q-limit MATPOWER reference |
| --- | ---: | ---: | ---: | ---: | --- |
| case2848rte | 98% | 1.945e-13 / 6.635e-12 | 5.679e-5 / 2.496e-3 | 6.439e-13 / 9.348e-12 | 1759 → 19 → 2578 |
| case2848rte | 100% | 1.944e-10 / 5.576e-9 | 8.346e-4 / 2.788e-2 | 2.820e-9 / 6.388e-9 | 1759 → 19 → 2578 |
| case2848rte | 102% | 3.504e-13 / 7.907e-12 | 6.543e-5 / 2.761e-3 | 3.632e-9 / 8.227e-9 | 1759 → 19 → 2578 |
| case89pegase | 98% | 1.283e-10 / 6.497e-9 | 1.283e-10 / 6.497e-9 | 1.283e-10 / 6.497e-9 | 913 |
| case89pegase | 100% | 1.559e-10 / 7.898e-9 | 1.559e-10 / 7.898e-9 | 1.559e-10 / 7.898e-9 | 913 |
| case89pegase | 102% | 1.894e-10 / 9.606e-9 | 4.552e-14 / 2.850e-12 | 4.552e-14 / 2.850e-12 | 913 |
| case2746wop | 98% | 4.168e-11 / 1.162e-9 | 3.073e-13 / 1.568e-11 | 3.073e-13 / 1.568e-11 | 28 |
| case2746wop | 100% | 4.438e-11 / 1.241e-9 | 3.962e-11 / 2.093e-10 | 3.962e-11 / 2.093e-10 | 28 |
| case2746wop | 102% | 4.890e-11 / 1.377e-9 | 3.755e-3 / 6.630e-2 | 3.755e-3 / 6.630e-2 | 28 |

![Maximum voltage differences before and after the original-reference intervention on the 36-run primary study](voltage-transfer.svg)

**French RTE.** The nominal discrepancy reached both thresholds. At 98% and 102%, a voltage-only test would miss both discrepancies; receiving-end Q on row 5 (1710 to 3) exceeded the terminal cutoff in both. With original Q limits, bus 19 finished at 11.97770859, 10.72836796 and 11.89942646 MW at the three loads. Widening only row 548 (source bus 1759) prevented both reference switches and restored bus 19 to its scheduled 12 MW in every run. The two off-nominal outcomes replicate the reference trajectory, although neither reproduces the nominal displacement in size. Non-monotonic displacement is visible even across this small range.

**PEGASE.** The 89-bus fictitious European grid had an online reference on bus 913 whose finite interval is [−269.94, 772.11] MVAr. Widening it had no measurable effect on native MATPOWER's computed state at these three loads. The exact source name appears in ten paths at the product pin, including earlier result files, so this is a cross-family comparison with prior project exposure. It does not count as an unseen-fixture test.

**Switch screen.** The preregistered initial-reference Q-range screen matched all six observed switch/no-switch labels in RTE and PEGASE; each of the three switched conditions was materially different. Native basic RTE Q at 98%, 100%, and 102% was 39.983799, 2.258058 and 14.517341 MVAr, each above +1 MVAr. In the constrained solves that original reference generator ended at **−1 MVAr** at each load. The basic solve anticipated the switch but the sign of the basic overflow would have predicted the wrong final bound. The three PEGASE basic Q values remained inside their original interval. All registered P1–P4 stratum predictions passed; outcomes and the six unrounded values are in the [primary ledger](ledger.json) and [screen results](switch-screen.json).

**Polish winter off-peak.** The source declares two online machines at bus 28, rows 9 and 10, plus offline row 8. Basic aggregate reference Q stayed inside [−20, 440] MVAr at all three loads, and MATPOWER retained bus 28 every time. Widening only those two online rows produced zero difference in MATPOWER's voltage and terminal components. The registered W2 agreement prediction passed at 98% and 100% and failed at 102%. W1, W3 and W4 passed at all three loads. The exact name case2746wop had zero matches in the original product code, research tree and workflows under the fixed pin. A related Polish summer case had previously been studied, so project-level source novelty applies to this exact fixture and pinned search scope. [Polish ledger](polish-ledger.json)

## Why the Polish error moved

At 102%, the largest V difference was at load bus 1347. The largest terminal difference was receiving-end reactive power on branch row 2983 (897 to 896). Native MATPOWER treated source generator bus 896 as PQ, produced +45 MVAr (its upper limit) and 1.0725727723 pu, above its 1.06882 setpoint. PowerGrid held the setpoint with +29.0615412 MVAr. In the original source, bus 896 has one online machine, row 199, and two offline machines. Five originally regulated PV buses had different final native limit-mode membership. The single-bus and five-bus counterfactuals below were selected from these observations. Baseline candidate-state hashes reproduced exactly in a fresh CI runner.

| Intervention on 102% Polish demand | Row 2983 receiving-Q gap, MVAr | Peak voltage gap, pu | Peak terminal gap, pu | Disagreeing controlled-bus memberships |
| --- | ---: | ---: | ---: | ---: |
| Original | 6.63035579 | 0.003754608 | 0.066303558 | 5 |
| Raise only row 199 Qmax from 45 to 10⁷ MVAr | 0.0000147122 | 0.000405267 | 0.010062176 | 3 |
| Widen online Q ranges on 230, 896, 1111, 1436 and 1912 | 0.0000000000380 | 3.28202e-11 | 6.88670e-10 | 0 |

The one-row intervention reduced the original local discrepancy by 99.99978%. Both engines then regulated bus 896 to its setpoint. The largest remaining branch discrepancy moved to sending-terminal Q on row 1381 (1.006218 MVAr) and the voltage peak moved to bus 1912. The five-bus treatment was jointly sufficient to restore numerical agreement. The experiment did not establish that all five changes were necessary, identify a unique internal decision order, certify either native full-case state, or estimate prevalence on other systems. [Intervention data](polish-intervention.json)

## Evidence and reproduction

* Native product commit [571a76e](https://github.com/SufianTA/PowerAgentBench/commit/571a76e99246320b1a9867d1fe520ca9ec88a4eb), [MATPOWER 8.1 source](https://github.com/MATPOWER/matpower/tree/1a828c7af590714499284e36ee9c81273388c594), [data attributions and model notices](DATA_SOURCES.md).
* [Primary matrix](https://github.com/SufianTA/PowerAgentBench/actions/runs/51408507805). All six original jobs and their aggregation passed and supply the published ledger. A slow package installation on the French nominal host prompted a [separately executed replay](https://github.com/SufianTA/PowerAgentBench/actions/runs/51411140830). All six input hashes and all three classification outcomes match. Three MATPOWER replay native-state and HTTP request hashes match exactly. The three PowerGrid native-state/request hashes differ across runners. Direct replay differences were at most 2.223e-13 pu in bus voltage and 7.518e-12 pu in terminal components. Across the three cross-engine pair summaries the largest change in a reported maximum was 1.131e-12 pu. [Original versus replay comparison](replay-comparison.json). The raw-archive manifest retains both runs. [Polish winter-off-peak run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51410184149) and [targeted intervention run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51411049988).
* [Independent screen and ledger verification](https://github.com/SufianTA/PowerAgentBench/actions/runs/51412519700). The first figure-verification run detected a character-encoding change in a plotted label. Republishing the UTF-8 separator restored byte-for-text equivalence with the computed figure, with no changes to numeric results.
* [Raw artifact identifiers and SHA-256 digests](raw-archive-receipts.json). The [public research release](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-diagnostic-research-v1.0.0) distributes the checksummed native evidence. Its downloadable archive retains native states, individual HTTP receipts and Octave transcripts. It includes the attributed RTE/PEGASE modified inputs. Polish case inputs can be reconstructed with [restore_polish.py](restore_polish.py) from the [pinned upstream model](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/data/case2746wop.m).
* The [primary workflow](../../../../.github/workflows/gridwork-load-transfer.yml) contains installation versions and paths. It runs transfer.py once per case and load. The [Polish workflow](../../../../.github/workflows/gridwork-polish-transfer.yml) and [post-hoc workflow](../../../../.github/workflows/gridwork-polish-intervention.yml) use the same engines. All native workflows use read-only repository permissions.

From this directory, with Python 3 and the downloaded evidence archives, run:

```sh
python verify.py ledger.json voltage-transfer.svg
python verify_archives.py ledger.json /path/to/evidence/archives
python restore_polish.py /path/to/MATPOWER/data/case2746wop.m /path/to/evidence/archives reconstructed
python verify_archives.py polish-ledger.json reconstructed
python verify_intervention.py reconstructed/polish-control-states.zip
python screen.py ledger.json /path/to/MATPOWER/data recomputed-screen.json
```

The raw verifiers reassemble and hash each candidate HTTP request, recompute maxima from native output vectors, hash Octave transcripts and compare actual source matrix mutations to the declared treatments. All testing was performed by the project team, with pinned engines on public offline snapshots; an independently run, unseen-case replication remains an open validation task.
