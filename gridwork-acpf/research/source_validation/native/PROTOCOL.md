# Transformer orientation on seven new native-converter study cases

Before any native solve for this panel, register one basic AC load flow on each of seven unchanged public cases. They are new to the three-source pandapower release experiment in [its protocol](../../adapter_revision_trial/upstream/PROTOCOL.md). They are a purposively selected mechanism panel. Static inspection of case files, including their row types, informed selection. No random or blind sampling is claimed.

## Fixed comparisons

Use the unmodified MATPOWER 8.1 files at revision `1a828c7af590714499284e36ee9c81273388c594`. Execute each upstream case function in Octave, including any unit conversions supplied in that function. Save the resulting source struct before solving and preserve the original file hash. Run (1) native MATPOWER 8.1 Newton with reactive limits off, (2) pandapower 3.5.6 stock `from_ppc`, and (3) the same installed `from_ppc` preceded by the released tap-only `prepare_pandapower_case`. Pin the project adapter and HTTP auditor to `2a7f85fbba56c276a89776dc578eb31207eef66e`. Preserve both source and engine-native outputs. Enable no generator grouping or limit enforcement. Use the upstream source matrix rows, including every offline element. The AC projection omits declared names, labels, areas and generation costs only. Reject unknown source fields that may affect physics.

| Source | Reason for inclusion before outcome measurement |
| --- | --- |
| case59 | Eighteen active, low-to-high, unshifted and uncharged off-nominal transformers. |
| case1888rte | A second independent case family with 166 rows meeting that same test and offline generator rows. |
| case39 | Same-voltage off-nominal transformer entries. |
| case118 | A second orientation control with transmission voltage levels. |
| case118zh | Distribution case with 15 normally open source branches and upstream unit conversion. |
| case_ACTIVSg200 | Synthetic transmission case with offline machines. |
| case300 | Eligible rows coexist with nonzero charging on reversed off-nominal transformers. The released adapter must decline the whole conversion. |

The counts above are static source observations. A low-to-high designation depends on the source end's nominal kV. Endpoint order in every reported candidate must instead be matched by physical bus IDs and the converter's own row lookup. The two kinds of reversal are distinct.

## Endpoints and predictions

Attempt all 21 registered cells. For each available native state reconstruct both complex terminal powers for every original branch using the independently installed PYPOWER 5.1.19 sparse source admittance matrix and that state's own voltage phasors. Report the largest absolute P or Q component discrepancy over both ends in MW or MVAr, its row, side and bus, and the source vs reported value. Calculate per-state original-source HTTP decisions at tolerance 1e-6 pu. Use the untouched MATPOWER state as a second comparator for largest bus voltage magnitude and largest terminal component deltas. Predictions: where low-to-high off-nominal rows are eligible, stock will exceed 1e-6 pu on at least one such row and correction will reduce their maximum below 1e-6 pu. On orientation controls the two pandapower arms should coincide, including any failures unchanged by the correction. On case300 the correction should explicitly decline; do not skip difficult rows to obtain a result. Record decisions, residuals and cross-engine comparisons separately. A terminal-mechanism success does not entail a pass for voltage control or every other source component.

Use pandapower's Newton method, flat initialization, voltage angles on, PI transformer model, tolerance 1e-9 MVA, 50 iterations, 60 Hz, numba and lightsim2grid disabled. Native MATPOWER Newton uses the source initial state, 1e-9 pu tolerance and 50 iterations. Preserve environment, errors, unsupported reasons, projection failures, nonconvergence and any disproved predictions. No substitute case, modified source, hidden retry or after-the-fact exclusion. Report nominal load only. These public test grids do not estimate prevalence in deployed or commercial systems.
