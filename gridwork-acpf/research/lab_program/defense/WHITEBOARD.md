# Changing the ends of a transformer

**Starting question.** On IEEE RTS-24, bus 7's end of line 7→8 reported 49.35068 MVAr in a local default conversion. The hosted result reported 26.83961 MVAr. That line is downstream of the modeling error. Is the discrepancy in Newton's method, reporting, network data, or control settings?

### Reconstruct the circuit before running the network again

Let A be the terminal with the tap, B the opposite end, z the series impedance, y=1/z and t a positive real turns ratio. Take a balanced, uncharged branch with zero phase shift. Voltages are complex and on consistent per-unit bases. Terminal currents point into the device. The source equations are

```text
I_A = (y/t²) V_A − (y/t) V_B
I_B = −(y/t) V_A + y V_B
S_k = baseMVA × V_k × conjugate(I_k)
```

Reverse the row, retaining terminal identities. The new diagonal coefficients must exchange positions and both off-diagonal entries must remain −y/t. Set t′=1/t and y′=y/t², so z′=t²z. Substituting those values meets all four requirements. A reciprocal ratio alone changes y′, hence the physical currents at fixed voltages. This derivation covers the adapter's verified uncharged, unshifted transformer subset; charging, asymmetry and phase shift require their own transformations.

### Predict, then test

From this directory run `python whiteboard.py --tap 1.08`. On the manufactured 100 MVA example reversing the tap alone changes an end power by **8.36078 MVA**. Correcting impedance as well gives agreement within **3.02e-14 MVA**. Before running `--tap 1`, predict that both encodings become identical. The executed terminal gaps were exactly zero. At t=0.94 the corresponding gaps were 10.62777 and 9.67e-14 MVA. These are fixed-voltage circuit tests. They isolate representation without involving Newton convergence.

### Connect the circuit to the full model

The fixed-phasor experiment identified five reversed transformer rows. Correcting them changed the solved voltage state, so a line outside that set also changed its reported powers. Across every hosted terminal the largest reactive difference fell from 22.51108 to 5.05e-12 MVAr, and bus 9 moved from 0.96280 to the hosted 1.00133 pu. The hosted platform's two installed engines already agreed. Change one quantity at a time: first the tap representation in basic mode, then the explicitly selected aggregate-generator policy in a separate reactive-limit run. Individual generator dispatch is a different claim.

**15-minute whiteboard rehearsal.** Minutes 0–3 draw the series impedance, tap and current directions. Minutes 3–7 derive the four coefficients. Minutes 7–10 predict the unity and 0.94 controls before running. Minutes 10–13 explain the difference between the five faulty model records and line 7→8. Minutes 13–15 answer “Would equal bus voltages prove the exported powers are correct?” Give a parallel-circuit counterexample. The applicant should give this explanation unaided in a live assessment.

[MATPOWER branch model](https://matpower.app/manual/matpower/Branches.html) · [Measured RTS-24 comparison](../../adapter_revision_trial/hosted_rts/OFFLINE_COMPARISON.md)
