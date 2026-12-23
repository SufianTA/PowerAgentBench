# Live board assessment · applicant sheet

You have 20 minutes to teach a lab engineer how to compare two balanced, steady-state AC power-flow exports. Use the board and a calculator. Give signs, units and source identifiers. The examiner will give one change during the session. Keep the verifier closed until you have written a prediction.

| Minutes | Your task |
| --- | --- |
| 0–3 | Open with the research question and one result that would change a maintainer's decision. Explain what the 24-case challenge and the six-network panel measured. |
| 3–8 | Draw the two-port below. Derive the terminal currents and signed complex powers. Identify what can remain unchanged when a program moves charging from a branch into bus shunts. |
| 8–12 | Name the strongest source-oriented witness for the example. Predict the outcomes of a convergence check, a paired magnitude check, a source audit that omits terminal reports, and a full audit. Show a calculation a new student can reproduce. |
| 12–17 | Receive the change. Write the location, unit and direction of the effect before running the numerical check. Identify which quantities you held fixed and how you would test your explanation. |
| 17–20 | Interpret a counterexample from the project in which the largest residual names a different location from the edited input. Describe the extra evidence needed to assign a cause. Close with what a new human reproduction would measure. |

## Circuit on the board

On a 100 MVA base, branch row 1 runs from bus 11 to bus 22. Its series impedance is $z=0.04+j0.12$ pu. Its total charging susceptance is $b=+0.08$ pu, divided equally at the two ends of the winding-side π circuit. A real ideal tap on the from side has ratio $t=1$, with winding-side voltage $V_f/t$. Bus phasors are $V_f=1+j0$ and $V_t=0.96-j0.08$ pu. Positive $P+jQ$ enters the named end of the branch. Use a component tolerance of $10^{-6}$ pu.

The original case specifies a charged branch and zero bus shunts. Export A reports this branch's powers. Solver B instead moves the charging to equivalent bus shunts and uses a branch containing only the tapped series impedance. B's exporter copies that internal branch's terminal powers into the original case's branch fields. Assume its convergence flag, bus IDs, voltages, generation and schedules otherwise agree with A. Explain how you would review B for a user who supplied the original case.

The examiner records what you demonstrate during this session. Tell them if you have already seen the worked answers.
