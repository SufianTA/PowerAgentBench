# Can a maintainer reach a correct diagnosis faster?

**Status.** Proposed independent human pilot. Enrollment, timing and analysis are prospective. Reserve separate people for curating cases, administering sessions and scoring responses.

**Design.** Enroll 12 power-systems or simulation engineers who did not build the checker or see the cases. Record prior AC and adapter-review experience, prior tool exposure, and eligibility before assignment. Compare each engineer's normal source inspection with the same workflow plus the released terminal-aware reviewer. Both conditions receive identical hardware, offline dependencies, reference manual and access to the source, native convergence and voltage outputs. Give everyone the same orienting exercise on a third case family.

**Test material.** An independent curator prepares six fresh adapters/fixtures in two matched packs, A and B. Each pack has one physically admissible alternative representation, one incorrect numerical export, and one case requiring abstention. Use different input networks, identifiers and edits in the two packs. Match source sizes and task demands across packs. Seal inputs, source calculations, acceptable locations and grading criteria before enrollment. The reference calculation must be independent of the released reviewer. Publish form construction after data lock.

| Random sequence | First block | Second block |
| --- | --- | --- |
| 1 | A, usual workflow | B, plus reviewer |
| 2 | A, plus reviewer | B, usual workflow |
| 3 | B, usual workflow | A, plus reviewer |
| 4 | B, plus reviewer | A, usual workflow |

Randomly assign three people to each sequence. Within each sequence rotate the three case types through the three positions in each block. Give a fixed break without correctness feedback between blocks. Each participant sees each case once. Use identical checklists and scripts, and record assistance and environment failures separately.

**Measure.** Start a monotonic clock when the files and instructions become visible. Stop on the first independently submitted final answer or at 12 minutes per case. A correct answer gives the disposition and required case-specific evidence. For a faulty export, require the affected source bus or terminal, quantity and units. An abstention must name the missing or unsupported condition. Predeclare a capped time score of elapsed seconds for a correct answer and 720 seconds for an incorrect, assisted or timed-out answer. Report actual time, disposition, censoring and assistance separately. A blinded scorer grades anonymized answers against the sealed key.

**Analysis and decision.** Freeze version, forms, allocation, endpoints and analysis script before opening outcomes. For each engineer average the three capped scores per condition and compare the two averages. Report the 12 paired differences, their median, and correctness counts by condition, pack and period. Report first-period results separately for learning effects. Retain failures and disclose withdrawals rather than assuming success. A negative paired median with at least as many correct unassisted answers under the reviewer motivates a larger trial. Twelve people and six purposively chosen cases constrain any estimate of general benefit.
