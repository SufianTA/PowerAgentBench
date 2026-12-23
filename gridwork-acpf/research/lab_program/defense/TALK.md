# Twenty-minute lab talk — When two power-flow tools disagree

**Audience.** A power-systems lab considering a version gate for imported networks. Use a clean checkout and an empty results directory. Keep the seven-page technical note, case ledger, sealed scorecard and terminal open. The presenter must take questions and change one input during the session. These notes are rehearsal materials; an applicant's live performance requires a real session.

| Time | Show | Question to settle |
| --- | --- | --- |
| 0:00–2:30 | IEEE RTS-24 circuit list and case comparison | Both engines converged. Did both solve the source circuit? |
| 2:30–6:00 | Hand-drawn two-terminal transformer | Which transformation leaves terminal currents invariant when the row is reversed? |
| 6:00–8:30 | Prediction and executable terminal example | What happens at unity tap and at a nonunity tap? |
| 8:30–11:30 | 24-case first-pass chart and C14 | Does a physical witness identify the cause? |
| 11:30–14:30 | Six-case panel, especially case2848rte | Can two converged outputs be outside the auditor's contract? |
| 14:30–17:30 | Revision-review CLI and portable intake | What can another maintainer reproduce locally? |
| 17:30–20:00 | Live examiner change and ownership questions | Can the presenter predict, inspect and bound the answer? |

### Start with a measurement an engineer can check

“On the six-bus handoff the voltages agree and the build says converged. An engineer still needs to decide whether to publish the branch data. I will show how to make that decision from the source model, and where that method stops short of identifying the cause.”

On RTS-24, show the 22.51 MVAr discrepancy at the sending end of line 7→8. Show both sides' actual values. Ask someone to predict whether the bad record must be that line. Explain the two experiments one would use to answer: compare at fixed phasors to locate a model difference; run the network again to measure how voltages and flows respond. The first found five transformers. The second showed the largest exported flow gap on an ordinary line. Make clear which behavior was observed locally and which two installed engines agreed on PowerArena.

### Draw, predict and execute

Draw A and B, voltages, series impedance and the tap at A. Put both terminal current arrows into the device. Write the four admittance coefficients. Swap the terminal order on paper; the diagonal coefficients must exchange positions. Derive t' = 1/t and z' = t²z. Ask for a prediction at t=1. Then run these from the repository root:

```sh
python gridwork-acpf/research/lab_program/defense/whiteboard.py --tap 1
python gridwork-acpf/research/lab_program/defense/whiteboard.py --tap 1.08
```

Read the units aloud. A difference in a complex terminal power is in MVA; the earlier RTS-24 result was a reactive component in MVAr. State the scope of this proof: uncharged, unshifted, real tap. Do not generalize the little script to arbitrary phase-shifting or asymmetric branches.

### Put the failure ahead of the headline

Show C14 before showing the 24/24 decision score. The program rejects the candidate, and the largest equation violation is real, but the generator of the exercise changed a bus voltage. A neighboring terminal is where the error manifests. Compare C04, the other exact root: reference-based voltage disagreement rejects a physically consistent state. Four rows with faulty terminal reports become admissible when observed terminal powers are withheld; an incomplete fifth is also wrongly admitted. The ablation asks whether the reports add information to this chosen case mix.

### Discuss the native panel without a solver ranking

Hold up one complete row from each engine on the French case. Identify source ambiguity at bus 172 and the separate bus-19 voltage gap. Compare basic with Q-limits and show the intervention record. Four abstentions correspond to one grid under two solvers and two settings. Report the profiler's failed forecast that at least one transmission pair would have different convergence or admission. State explicitly whether the controlled interventions establish necessity, sufficiency, compatibility with a mechanism, or just association.

### Demonstrate the deliverable, then hand over the keyboard

```sh
python gridwork-acpf/research/lab_program/contribution/rts24.py
python gridwork-acpf/adapter_review/review.py pair \
  gridwork-acpf/research/lab_program/handoff/participant/source.json \
  gridwork-acpf/research/lab_program/handoff/participant/revision_a.json \
  gridwork-acpf/research/lab_program/handoff/participant/revision_b.json --profile basic
```

The second command intentionally exits 2 for the inconsistent candidate. Have the audience read the source component, terminal and units from the report. Use the examiner's fresh exercise for a live defense, keeping its answer key out of view. Close by identifying one claim the evidence supports (“this export is inconsistent at bus 5 on row 8”) and one question requiring more data (“which conversion stage introduced it?”).

**Takeaway for the lab.** A useful regression test ties a reproducible decision to source identities and separately tests the cause. Before adoption, run the sealed human crossover and have a maintainer choose a new network. The existing system and its downloadable release are ready for those tests.
