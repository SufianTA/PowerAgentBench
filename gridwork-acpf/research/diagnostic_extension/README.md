# What explains a disagreement between AC power-flow solvers?

PowerGrid v1.1 checks an AC power-flow export against the original circuit and can test which one or two reported values, replaced from an independently admissible reference, would restore agreement with the equations. An engineer can inspect the original equation witness, the substituted fields, and the recalculated result. Two prospective studies measured when that extra information helps. A separate experiment tested how disagreements in generator voltage control transfer across operating conditions.

[Download the research release, both offline kits, the report and native data](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-diagnostic-research-v1.0.0) · [Download the v1.1.0 reviewer](https://github.com/SufianTA/PowerAgentBench/releases/download/powergrid-adapter-review-v1.1.0/powergrid-adapter-review-v1.1.0.zip) · [Original research program](../lab_program/README.md) · [Frozen extension objectives](DELIVERY.md)

[Where to test the product](try/README.md) · [Launch qualification and seven upstream PRs](try/QUALIFICATION.md) · [Research addendum (PDF)](paper/restoration-study.pdf) · [Methods and reproduction](challenge/README.md)

[Run the public two-bus browser trial](https://powergrid-source-review.steve-d-engineering.chatgpt.site/) · [Use the offline reviewer on your own export](https://github.com/SufianTA/PowerAgentBench/releases/download/powergrid-diagnostic-research-v1.0.0/PowerArena_Source_Review.zip)

In the browser, press **Run source review** at the default +4 MVAr setting. The two-bus circuit implies −1 MVAr at the branch's sending end. The adjusted export reports +3 MVAr and retains its archived verified label. Set the adjustment to zero and rerun to see both exports pass. The public page uses generated inputs. For your own compatible PowerArena export, run the offline CLI with its original MATPOWER file.

## Locating a bad reported field

| Condition | Equation-checked substitutions | List every difference | Largest equation residual |
| --- | ---: | ---: | ---: |
| 18 single-field errors, reference at original solution | 18/18 exact | 18/18 exact | 11/18 exact |
| Six pairs, reference at original solution | 6/6 exact | 6/6 exact | 0/6 exact sets |
| Two triples, reference at original solution | 0/2 exact | 2/2 exact | 0/2 exact sets |
| Eight errors or pairs on unchanged channels across two valid solutions | 8/8 exact | 0/8 exact, 32 extra fields | 4/8 exact sets |
| Four errors whose intended value is absent from the alternate reference | 0/4, four abstentions | 0/4 exact | 2/4 exact |

The original source dispositions matched all 43 primary and 14 supplemental labels. This includes clean, unsupported and ambiguous controls. A curator applied all 34 proposed repairs and compared their complete states to independent numerical references. Two identical observed inputs represented different generating histories. The same repair worked for both observations, and matched the planted field set in one of the two histories.

The first-pass predictions were deposited before the keys were disclosed. The 43 primary rows have 42 unique observable envelopes on four purpose-built small networks. The supplement uses a three-bus circuit with two mathematical AC solutions. Its low-voltage solution is below the source operating-voltage minimum. These data measure an identifiable error mechanism under specified conditions. They do not estimate its frequency in commercial adapters. [Full scoring, including failed cases](challenge/README.md) · [First-pass reproduction](https://github.com/SufianTA/PowerAgentBench/actions/runs/51409891024)

## Voltage control on three native network models

The study design covered 60 native power flows with MATPOWER 8.1 and PowerGrid. A separate repeat of the nominal French stratum added six executions. Across hosts, all six input hashes and the three MATPOWER state hashes matched. The three PowerGrid states differed at floating-point precision. The maximum terminal discrepancy in the original Q-limit comparison differed by 1.13×10⁻¹² pu. The study classifications and switching trajectories reproduced. The main design contained 36 runs on France's 2,848-bus case and the 89-bus PEGASE case. A separately registered extension added 18 on a 2,746-bus Polish winter model, followed by six exploratory runs on the Polish discrepancy. Load factors were 0.98, 1.00 and 1.02, with the original generator schedules and a declared balancing convention. Each run used the source model, native solver and a separate source audit. All 60 study runs converged. The common source auditor accepted 18 and abstained on 42. The original French and Polish source files contain control labels for which the common auditor abstained. Their measured differences describe the native outputs and interventions. They do not establish which solver gives a physically preferable grid state.

| Network | Prediction tested | Observed result |
| --- | --- | --- |
| French RTE, 2,848 buses | A reference-generator limit caused differences at nearby loads. | At all three loads MATPOWER switched reference from bus 1759 to 19 and then 2578. Widening the original reference capability suppressed both switches and reduced both discrepancies below their registered thresholds. At 98% and 102%, voltage alone was already below its threshold while a terminal discrepancy exceeded its own. |
| PEGASE, 89 buses | The reference would stay fixed and the solvers would agree at all three loads. | All three Q-limit comparisons met the prediction. This network had appeared in earlier project work. |
| Polish winter model, 2,746 buses | The fixed-reference result would transfer to a different multi-generator reference case. | At 102% load, the reference stayed at bus 28, but widening both reference generators left a 0.00375461 pu voltage difference and a 6.63036 MVAr terminal difference. That cell falsified the registered agreement prediction. |

In the Polish follow-up we changed one source quantity. Increasing generator 199's upper reactive-power limit reduced the initial 6.63036 MVAr witness to 0.0000147 MVAr. A material difference persisted elsewhere. Widening limits at five previously identified PV buses reduced the largest network-wide terminal component difference to 6.89×10⁻¹⁰ pu. These deliberately large limits are diagnostic interventions on an offline model. The five-bus treatment was jointly sufficient in that model. Its minimum sufficient subset is undetermined. [Native protocols and results](transfer/README.md) · [Polish intervention protocol](transfer/POLISH_INTERVENTION.md)

## Independent human evaluation

The [downloadable operator kit](pilot/PowerGrid_Operator_Study.zip), with its [administrator manual](pilot/README.md), implements the preregistered crossover experiment. Its treatment pins v1.0.0 to study terminal-aware review. The v1.1.0 field-substitution feature has its own blinded software evaluation above. Each of 12 eligible engineers would review six concealed tasks under two conditions using identical source material. The endpoint combines a correct diagnosis with the time to reach it. Timing includes failed or assisted attempts with a prespecified cap. The kit withholds outcomes from the human-mode analysis until collection closes and blinded scoring is locked.

The full rehearsal exercised 72 slots, including one timeout, one assisted submission and one incorrect answer. Seventy-one answers were scored and an independent calculation reproduced all 72 capped scores, all 12 participant differences and their median. All 13 regression tests pass from the rebuilt ZIP on both [Windows and Linux](https://github.com/SufianTA/PowerAgentBench/actions/runs/51412077390). The session uses a live deadline even if the browser is idle. Twelve scripted participants and a virtual clock establish software behavior. Human enrollment, observed diagnosis times and a human-benefit estimate remain outstanding. A study on real participants also requires independently curated private tasks and a separate human scorer.

## Platform integration and contribution status

The [offline PowerArena ZIP importer](arena_bridge/PowerArena_Source_Review.zip), with its [source-format guide](arena_bridge/README.md), reads a private custom result archive and the original uploaded fixture, checks their provenance and units, and runs the source reviewer on the exported state. Across three historical downloads, four of seven solver outputs passed the source check. The two-bus pandapower export carried a hosted verified label. At the sending end of branch 2, it reported 20.91240 MVAr against 14.54700 MVAr reconstructed from the source circuit and exported phasors. In the IEEE 57-bus Q-limit case, two solver outputs received inconsistent verdicts from the same independent source checker. Both have their largest witness at bus 3, where the reported voltages were about 0.98443948 pu and the nearest admissible target was 0.985 pu. The importer records platform status and local findings separately. The [seven measured results](arena_bridge/historical-measured.json) contain numerical witnesses and provenance checks. The raw private archives are excluded. To use the downloadable tool, unpack it in an empty directory and run

```sh
python review-export.py results.zip original.m --output receipt.json
```

Use the unchanged original uploaded file. The bridge verifies its byte digest, profile, units and component identity before comparing the tables. It supports the two named AC profiles for the recorded PowerIO 0.12.5 custom CSV contract and literal MATPOWER v2 inputs. Unsupported sources or ambiguous identity produce an indeterminate result. The included synthetic case also runs offline. [Bridge CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51412372619)

PowerArena's public custom-run interface accepts a network case, analysis profile and a selection of installed solvers. The platform returns engine tables and verification outcomes. PowerGrid's canonical [result exporter and adapter card](../../arena/README.md) and [maintainer intake test](../lab_program/contribution/README.md) can be used from this fork. On a historical private IEEE RTS-24 platform download, the tap-corrected local pandapower result matched the hosted pandapower output to 6.67×10⁻¹⁶ pu in voltage and 5.05×10⁻¹² MVAr at the branch terminals. Both hosted engines already satisfied the original equations on that case. [Numerical receipt](../adapter_revision_trial/hosted_rts/OFFLINE_COMPARISON.md) · [Official case upload](https://powerarena.dev/upload/) · [Official adapter review](https://powerarena.dev/about/#adapter-review)

As of December 23, all seven upstream contributions were open drafts on the Power-Agent organization. The standalone release and the new studies are on SufianTA's fork. An upstream merge or public PowerArena deployment is an external milestone. [Seven PRs and repository comparison](../../POWERARENA_CONTRIBUTION.md)
