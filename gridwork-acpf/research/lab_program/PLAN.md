# Official PowerGrid research engineering plan

Adopted 23 December 2026 on the project owner's instruction. This is the work plan for the PowerGrid fork. Institutional sponsorship, employment, platform adoption and authorship require their own decisions. The nominal time budget is 12 hours per week for 90 days. Experiments may run concurrently; records give actual execution order.

## Question

Given two converged AC power-flow outputs, can a maintainer identify whether the first actionable discrepancy is in the network representation, branch reporting, generator-control policy, feasibility tolerance, or the available evidence? A residual identifies a violated physical relationship. A causal explanation additionally requires a controlled intervention.

## Milestones and acceptance evidence

| Target | Deliverable | Acceptance evidence |
| --- | --- | --- |
| Week 1 | Defend RTS-24 and reproduce the tap correction | One-page transformer derivation, executable reversal test, repeatable RTS-24 comparison and 15-minute whiteboard script. The applicant delivers the defense in person. |
| Week 2 | Freeze the ablation and decision rule | Immutable thresholds and four methods: convergence, paired voltage agreement, original-source audit, same audit without branch reporting. Classify uncertainty separately. |
| Week 3 | Prepare 24 opaque cases | Curator retains the answer key. Eight cases in each engineering category; use two development grids and record lab/classifier access limits. |
| Week 4 | Ship a one-command reviewer | Read original source and candidate, report decisions with actionable elements, units and error, and pass clean installation. Record human reproduction separately. |
| Week 5 | Blind first pass | Commit all predictions and runtime before opening truth. Score abstention, false admissions and location. Preserve first-pass misses. |
| Week 6 | Six-network external-engine sweep | Six held-out or explicitly new-to-project cases, two independent solver families, two requested control profiles. Keep all 24 outcomes including failures. |
| Week 7 | Causal investigation | Isolate the hardest disagreement, or provide a separately labeled diagnostic control, with before/after predictions and source evidence. |
| Week 8 | Ablation and computational cost | Table and figure across methods using identical inputs. Scores for engineered cases and descriptive cross-engine results are distinct. |
| Week 9 | Old/new adapter review | Release, CLI, CI example, input and result provenance, quick start. |
| Week 10 | Independent handoff | Measure time and diagnosis in a new environment. Internal agent rehearsal is identified. A human engineer's observations require an actual participant. |
| Week 11 | Six-to-eight-page technical report | Include methods, failures, numbers linked to artifacts, limitations, and authorship/provenance notes. |
| Week 12 | Focused PowerArena contribution | Portable regression, expected values, one verification command, maintenance and integration instructions on this fork for review. |
| Days 85–90 | Defense and transfer | A 20-minute talk, live-change demonstration, scoring rubric and a one-page follow-on proposal. Only a live session can establish the applicant's performance. |

The project lead owns integration and final checking. Separate agents handle the blind challenge and the diagnostic software. Another agent handles the native panel. Agent tests and CI are recorded as such. No human endorsements are inferred. Known development cases include RTS-24, case6ww and every case previously reported in the project. An independent common artifact can be meaningful engineering evidence even when the available sample cannot establish a field failure rate. Report negative results and all missing observations.

See [execution record](README.md) for completed deliverables, versions and remaining dependencies.
