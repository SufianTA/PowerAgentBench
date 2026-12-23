# PowerGrid research engineering program

[Official 90-day plan](PLAN.md) · [Seven-page technical report](paper/PowerGrid_Research_Note.pdf) · [Version 1.0.0 standalone release](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-adapter-review-v1.0.0)

**Research question.** When two power-flow tools disagree, can a reviewer decide whether an export meets the source model and identify where the discrepancy first becomes visible? A failed equation points to an observable symptom. A claim about cause requires an intervention.

**Principal result.** Full source physics classified 24/24 internally concealed inputs correctly, compared with 19/24 after removing terminal reports, 10/24 from paired voltage magnitudes and 9/24 from convergence. It located the planted error on 7/8 numerical failures. A separate six-network study ran 24 native solves. All converged, 20 were admitted by the common source auditor, and four abstentions came from one source ambiguity. On the French 2,848-bus case, widening only the original reference generator’s reactive limits reduced the voltage difference from 8.35e-4 to 2.82e-9 pu. The native trace showed reference-bus switches from 1759 through 19 to 2578. Widening the original reference limit eliminated both switches. The registered hypothesis predicting a difference in convergence or admission between the engines failed.

The [subsequent diagnostic extension](../diagnostic_extension/README.md) tests field localization on two new concealed panels, repeats the regulator intervention at nearby demand levels and implements the prospectively specified operator study as downloadable software. The original first-pass measurements below remain available for comparison.

## What was delivered

| Assignment | Execution and evidence |
| --- | --- |
| 1. Defend and reproduce | [Transformer derivation and 15-minute whiteboard exercise](defense/WHITEBOARD.md), [working live-change demo](defense/whiteboard.py), [clean CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51387040746). [Fresh analysis](defense/REPLAY.md) of the authorized historical hosted archive reproduced every value in its published numerical receipt. The hosted job itself was not rerun in this program. |
| 2. Freeze methods | [Preregistered methods](predictions/METHODS.md), [six-network protocol](panel/PROTOCOL.md) and [curator plan](challenge/PROTOCOL.md), all fixed before scoring. |
| 3. Seal challenge | [Digest commitment, source, input batch and disclosed truth](challenge/). Separate agents selected cases and built the reviewer. Two small networks underlie the 24 inputs. |
| 4. One-command use | [Reviewer interface](../../adapter_review/README.md), [verified clean-install and release job](https://github.com/SufianTA/PowerAgentBench/actions/runs/51387466195). Human lab-member reproduction still requires a participant. |
| 5. Grade first pass | [96 original predictions](predictions/first-pass.json); [immutable scoring and original CSV](challenge/README.md). No result was relabeled. |
| 6. Test additional grids | [Original attempt](panel/first_attempt.json), [final ledger](panel/ledger.json) and [six-network analysis](panel/README.md). Six previously unlisted case names, two native implementations, two requested profiles. An early transport failure is preserved. |
| 7. Test the hardest discrepancy | [Full-network interventions, reduced case and reference-switch trace](panel/CAUSAL_CASE.md). Original and exploratory observations have different evidentiary roles. |
| 8. Quantify incremental value | [First-pass figure, confusion matrices and timing](challenge/README.md) and the [six-grid voltage figure](panel/panel-voltage.svg). Full physics detected four extra numerical errors and correctly abstained on a fifth incomplete export. |
| 9. Release revision comparison | [Tagged standalone package](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-adapter-review-v1.0.0). The release CI checked 8 product tests, 18 existing audit tests and all 96 original method judgments. |
| 10. Observe an independent handoff | [Fresh internal participant's written diagnosis](handoff/first_response.md), [timing, limits and feature change](handoff/README.md). The participant correctly isolated +6.125 MVAr and requested a shared-source command. A human engineer's unaided evaluation remains open. |
| 11. Write and review | [Technical note](paper/PowerGrid_Research_Note.pdf), [build source](paper/build.py), [referee report](examination/REFEREE.md). An internal critical review is distinct from journal peer review. |
| 12. Deliver maintainer contribution | [PowerArena intake case, reference values, CLI and maintenance notes](contribution/README.md). Executes entirely from a fresh checkout. Available for review on the project fork. |
| Days 85–90. Present and transfer | [20-minute speaker and demonstration notes](defense/TALK.md), [applicant prompt](examination/APPLICANT.md), [examiner rubric](examination/EXAMINER.md), and [one-page human follow-on study](examination/FOLLOW_ON.pdf). Candidate performance requires a live session. |

## Milestone decisions

**Day-30 gate.** Reproduction and prospective design have technical evidence. Personal whiteboard ownership and reproduction by a human colleague await observation.

**Day-60 gate.** The blind run, per-method ablation, six-network ledger and controlled investigation are available for inspection. Error location and causality are scored separately. There is no claim about population error rates from the 24 constructed examples.

**Day-90 gate.** A versioned release, reproducible study, research note, lab talk, modified-input exercise and transfer kit are delivered. Human evaluation, applicant defense and any decision on adoption or hiring remain outside these measurements. This work was executed in parallel on the recorded dates, not over 90 elapsed days.

## Run a complete public check

From a fresh checkout of this branch, run:

```sh
python gridwork-acpf/research/lab_program/contribution/rts24.py
```

The known default export must be flagged and the corrected export must pass. This tests archived native outputs against the current reviewer. For a native rerun, use the solver workflows linked from the panel and [previous version-comparison study](../adapter_revision_trial/README.md). For a new candidate from another adapter, use the intake instructions and original source orientation.

## Responsibility and provenance

The project owner commissioned this work. AI agents performed curation, implementation, native experimentation, handoff rehearsal, technical review and drafting. Automated evidence establishes what the code did and which predictions preceded unblinding. It does not establish the owner's unaided performance, unaffiliated human review, academic appointment or installation of this package on PowerArena.
