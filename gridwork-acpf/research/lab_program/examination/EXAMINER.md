# Examiner key · charging moved to bus shunts

Give the applicant only [APPLICANT.md](APPLICANT.md). This is a public practice form. Record previous exposure, assistance, actual duration and observed performance. Use a fresh parameter choice or alternate form for an assessment that requires surprise. No applicant has been rated by this document.

**Opening.** Ask for one engineering decision with its denominator. Full source physics detected all eight intentionally faulty exports, but its primary witness matched the edited location in seven. The native panel instead compared six grids × two profiles, yielding twelve pairs and 24 native runs. Four runs on one unsupported source drew abstentions. Credit a different, accurately scoped result.

**Board derivation.** With a real ratio $t$, write $W=V_f/t$ and $I_s=(W-V_t)/z$. The source currents into the branch are $I_f=(I_s+jbW/2)/t$ and $I_t=-I_s+jbV_t/2$. At each end $S_k=100V_k I_k^*$ in MW + jMVAr. Taking charging out of the branch and adding $jb/(2t^2)$ and $jb/2$ to the two bus diagonals preserves the network admittance matrix. Charging contributes negative terminal Q at this sign convention. The original report therefore needs the capacitor terms even when a solver internally externalizes them.

At $t=1$, $I_s=0.7-j0.1$ pu. The two reports have identical terminal P and a 2 MW sum, the resistive loss. B overstates branch Q by 4.000 MVAr at bus 11 and 3.712 MVAr at bus 22. The largest witness is row 1, from, Q, expected +6.000 MVAr and reported +10.000 MVAr. The allowed error is 0.0001 MVAr on this base. All three simpler checks accept B. The full checker finds B inconsistent. A passes.

**Reveal at minute 12.** “Replace the real from-side tap with $t=1.25$, hold the *two bus phasors* fixed, and keep the winding-side π charging unchanged. What two bus shunts exactly reproduce the new source? Which original branch report now has the largest error? If B instead leaves the old 0.04 pu capacitor at bus 11, predict the sign and size of its nodal Q error there.” Ask for a prediction on the board before opening the verifier.

| Ratio | Original from, MW + jMVAr | Series-only from | Original to | Series-only to | Larger Q overstatement |
| --- | --- | --- | --- | --- | --- |
| 1.00 | 70 + j6 | 70 + j10 | −68 − j7.712 | −68 − j4 | 4.000 MVAr, from |
| 1.25 | 16 − j114.56 | 16 − j112 | −8 + j132.288 | −8 + j136 | 3.712 MVAr, to |

After the change the equivalent shunts are 0.0256 and 0.0400 pu. At the fixed phasors the equivalent internal model still has identical nodal injections. Its series-only report misses 2.560 and 3.712 MVAr in the branch reports. A naive external 0.0400 pu at bus 11 adds 0.0144 pu excess susceptance. The net complex power entering that modeled network at bus 11 is **1.440 MVAr lower** than the source's value. A statement in terms of excess capacitor injection has the opposite, equally valid sign if declared. Changing the tap at fixed phasors changes the required generation/load. To study the original demand at the new tap one must solve again.

**Verify.** Run `python check_board.py` in this directory. It compares the four admittance entries and two independently evaluated terminal-power formulas. It then constructs a slack/PQ case with those exact phasors at each tap and checks both exports with the released reviewer. The printed primary witness moves from `branch:1:from` to `branch:1:to`. Award the derivation points for equivalent phasor or admittance-matrix reasoning. Answers within 0.01 MW/MVAr or 0.0001 pu for shunts are adequate on the board.

**Closing.** C14's edited voltage magnitude belongs to bus 55. The largest full-physics residual was 9.9123 MVAr on branch 1 at its from end. Changing only that magnitude back and replaying the source checks tests the editing hypothesis. A second candidate or instrument reading is needed to decide whether an analogous field observation represents a wrong voltage or a wrong terminal report. A diagnosis rehearsal by a software agent leaves a human engineer's time and the applicant's personal performance unobserved.

## Scoring during an actual session

Award one point for each of the two observable actions per row. Mark an unobserved row “unobserved” and withhold the total until administration is complete. A supplied answer receives zero for that action. Record aids or hints. A pass for this practice form requires at least 8/10 and both live-change points.

| Section | First point | Second point |
| --- | --- | --- |
| Scope | States a correct challenge result with its denominator | Explains what the native panel and human trial each measure |
| Model | Draws the tap and π and derives both terminal currents | Uses conjugation, signed terminal orientation and base conversion correctly |
| Initial diagnosis | Computes the baseline from/to Q residuals and identifies the primary witness | Predicts all four diagnostic verdicts and relates them to what the methods see |
| Live change | Derives the two new shunts and calculates the signed naive nodal error | Predicts the changed primary terminal and both new Q residuals before replay |
| Scientific defense | Uses C14 or an equivalent sourced example to separate symptom and hypothesized cause | Proposes an isolated test and identifies which comparands or conditions must stay fixed |

Session ID ______  Date/time ______  Examiner ______  Candidate ______  Prior exposure ______  
Independent time to written prediction ______  Prompts/hints ______  Aids ______  Actual elapsed ______  
Points per row ___ / ___ / ___ / ___ / ___   Total ___ / 10   Evidence/quotes __________________
