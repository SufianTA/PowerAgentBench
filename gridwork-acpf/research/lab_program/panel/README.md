# Six-network power-flow transfer study

Two independent implementations solved each of six named public AC networks twice, with voltage regulators free to hold their setpoint, then with each engine's native reactive-power limit policy enabled. The external reference was MATPOWER 8.1 in Octave. The second implementation was PowerGrid's separate NumPy/SciPy Newton solver, executed with its shipped CLI. Both received the same source matrices, and the pinned PowerGrid HTTP auditor assessed each converged result. These are 12 pairs and 24 runs on six grids. The study is an agent-selected, internally run test.

## Results

| MATPOWER fixture | Buses | Basic max voltage gap, pu | Q-limit max voltage gap, pu | Q-limit max branch component gap, pu | HTTP outcomes across four cells |
| --- | ---: | ---: | ---: | ---: | --- |
| case10ba | 10 | 7.69e-11 | 7.69e-11 | 1.87e-10 | 4 accepted |
| case74ds | 74 | 1.82e-10 | 1.82e-10 | 8.17e-9 | 4 accepted |
| case1197 | 1,197 | 7.36e-7 | 7.36e-7 | 2.95e-8 | 4 accepted |
| case59 | 59 | 9.33e-15 | 9.33e-15 | 3.41e-13 | 4 accepted |
| case2737sop | 2,737 | 1.57e-13 | 8.21e-11 | 1.97e-10 | 4 accepted |
| case2848rte | 2,848 | 1.94e-10 | 8.35e-4 | 2.79e-2 | 4 indeterminate |

![Native voltage and terminal-component differences for both profiles on the six selected networks](panel-voltage.svg)

All 24 solves converged. The original basic-profile prediction was only partly right: the six voltage and terminal comparisons met both registered thresholds, but two basic states could not be admitted under the input contract. The Q-limit prediction of a divergence in native convergence or admission decisions was incorrect. The one **numerically material** pair nevertheless produced the same abstention from the shared auditor. Its input declared bus 172 a regulating PV bus, yet the only generator at 172 was out of service. This source ambiguity predates either solve.

The [causal case study with original and reduced electrical equations](CAUSAL_CASE.md) reports preregistered counterfactuals and includes both actual one-branch numerical witnesses.

The largest cross-engine Q-limit voltage gap was at bus 19 in the French case. The largest branch gap was a reactive-power component measured at the receiving terminal of source branch row 5 (1710→3), 2.78779 MVAr on the 100 MVA source base. Separate electrical and control tests are necessary to attribute this difference. Figures in this paragraph compare native state vectors and do not certify either complete state.

The three distribution networks have one generator, so those Q-limit cells exercise a zero-PV-control regime. The Australian source uses unbounded reactive capability on its generators. The physically informative limit-policy comparisons in this panel are concentrated in the Polish and French networks. Related country/family cases were used in earlier work. The exact six case names returned zero matches in the project and workflow text under the frozen commit; this does not establish in-person blinding or complete family independence.

## Evidence and reproduction

* [Frozen selection, predictions, thresholds and ranking](PROTOCOL.md) and [source files](https://github.com/MATPOWER/matpower/tree/1a828c7af590714499284e36ee9c81273388c594/data).
* [First trial](https://github.com/SufianTA/PowerAgentBench/actions/runs/51386304666) and [first outcome ledger](first_attempt.json). The JSON exporter initially preserved reactive infinity markers but missed positive infinity in Australian generator Pmax. Four of 24 cells stopped before execution. The corrected exporter retains that metadata as an explicit string. Repeating the same frozen inputs removed the harness failure.
* [Complete 24-cell ledger](ledger.json), including source and request hashes, residuals, original status and group-level abstentions. [Successful execution and downloadable native states](https://github.com/SufianTA/PowerAgentBench/actions/runs/51386707473).
* Checkout the [workflow](../../../../.github/workflows/gridwork-lab-panel.yml) with the two pinned source trees. With Octave and the pinned Python dependencies installed, set `MATPOWER_ROOT` to the MATPOWER root, `PANEL_PRODUCT` to the pinned product's `gridwork-acpf` directory, and optionally `PANEL_OUTPUT_DIR` to an empty directory. Run `python panel.py` from this folder, followed by `python intervene.py`. The primary JSON file, twelve paired comparisons and individual HTTP receipts are written below the output directory.

The native Newton iteration option of 50 is specified to both engines. Native MATPOWER can perform additional Newton solves as the reactive-limit outer loop changes the controlled buses (199 cumulative iterations were reported for Polish qlim). PowerGrid uses a cumulative budget of 50 and a different control algorithm. These native resource policies limit interpretation of timing or iteration comparisons. Per-process times retain engine startup and output serialization; they are diagnostic metadata.
