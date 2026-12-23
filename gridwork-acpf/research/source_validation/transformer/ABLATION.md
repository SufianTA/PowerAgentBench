# Secondary component ablation

The combined repair has already been run on case300, case39, case1888rte and 20 constructed transformer fixtures. The purpose of this post-result experiment is to distinguish orientation normalization from native terminal metering of branch charging. Test the same 23 inputs, start choices, versions and full source contract. Keep the original stock, candidate and MATPOWER outputs.

* Series-only arm: orient source transformer models HV first, replace the original tap by its reciprocal with negated phase on a flipped row, transform series impedance and retain the conventional symmetric charging coefficient (divide b by tap magnitude squared on a flipped row). Use pandapower's ordinary importer and its branch results; do not add terminal shunts.
* Charging-only arm: use the original directed series row, put its charging in the candidate's two native terminal shunts, run pandapower, and add back only the solved per-shunt meter readings. Do not rectify low-voltage-first taps.
* Compare maximum single-coordinate own-state residual, native MATPOWER agreement, full-source decisions, and nonconvergences. No summing absolute worst-case effects at different buses; no assumption that both interventions are necessary on every case.
