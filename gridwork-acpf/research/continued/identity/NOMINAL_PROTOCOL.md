# Post hoc sensitivity to missing nominal voltage

Two original panel members failed with an invalid division during native pandapower power flow. Each source contains only zero values in its nominal bus kV column. This follow-up, defined after the original results, attempts the exact zero-kV input again and then replaces only that column with all 110 kV or all 220 kV. Neither common voltage is asserted to be the network's true equipment voltage. They supply positive normalization scales for the conversion experiment.

Native PYPOWER bus voltages, angles and terminal P/Q must be bitwise equal across all three nominal scales on each source. Counterfactual native convergence and verdicts are measured, including failures. Native bus magnitude/angle differences between the 110 and 220 conventions are reported. A new result on either convention belongs to this representation sensitivity. The original six-case panel keeps its denominator and both unavailable original inputs.

Run the two released and quantity-corrected arms with the same precision perturbation, thresholds, native solver and fixed controls as the first panel. The result survives this test only for variants where the intended scalar bounds are independently satisfied. These changes to experimental input data are unsuitable for reconstructing actual equipment ratings or voltage levels.
