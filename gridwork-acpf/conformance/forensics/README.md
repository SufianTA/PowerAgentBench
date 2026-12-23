# A constant angle offset and missing terminal charging in published AC power-flow tables

PowerArena's December 21 demo release identifies harness revision `745ce61` and PowerIO 0.12.5. These diagnostics explain six output comparisons in the independent [public-release audit](https://github.com/SufianTA/PowerAgentBench/actions/runs/51262484579). The original same-profile comparison against the published MATPOWER tables is retained in each record. The diagnostics do not change a submitted result or the platform's scores.

## PyPSA on IEEE 118

The MATPOWER 8.0 source assigns 30 degrees to slack bus 69. Its published MATPOWER result reports 30 degrees and the basic-profile PyPSA result reports zero. All 118 bus angles differ by approximately −30 degrees. Subtracting the signed offset measured at the designated slack leaves a maximum bus angle difference of 3.89e−15 radians. Independently, all 186 branch angle drops agree within 1.67e−15 radians. Perturbing a single non-slack bus by 0.002 radians still produces a failure after alignment.

A reporter could show both the original slack-angle convention check and a comparison of relative angles. The two checks answer different questions.

## Terminal reactive powers on two networks

The LightSim2Grid and pandapower basic-profile tables on IEEE 118 disagree with MATPOWER at two circuits, 68–116 and 86–87. The pandapower reactive-limits profile has the same pattern. On ACTIVSg2000 the basic-profile tables of both engines disagree at one circuit, 7161–7292. In every run, the deviating set is exactly the energized branches carrying both explicitly encoded unity tap and nonzero charging susceptance in the pinned MATPOWER input.

For each end we reconstructed series current from the published run's own voltage phasors. For a circuit with total charging susceptance B, the standard pi-model charging contribution to sending reactive power is −B |Vf/tap|²/2 and to receiving reactive power is −B |Vt|²/2, in per unit. We tested seven choices of terminal charging allocation. Only omitting the charging at both ends reproduces the affected reported Q values within the comparison threshold of 1e−4 pu. The maximum series-only residual across the affected terminals is 3.18e−14 pu. All remaining branch terminal Q values fit the full pi model within 4.45e−13 pu.

| Physical check | IEEE 118 | ACTIVSg2000 |
| --- | ---: | ---: |
| Maximum absolute Q balance residual from the published tables | 0.08282205 pu | 0.000818678 pu |
| Buses above 1e−4 pu | 4 | 2 |
| Largest residual after accounting for the predicted charging, across the audited runs | 1.53e−12 pu | 1.03e−9 pu |
| Buses still above 1e−4 pu | 0 | 0 |

The ACTIVSg2000 input has four parallel circuits between buses 7161 and 7292. All four have the same series resistance, reactance, total charging and effective unity tap. The circuit with raw TAP=1 shows series-only terminal Q. The three circuits with raw TAP=0, MATPOWER's unity sentinel, show full pi-model Q. One rating also differs, but ratings never enter these fixed-control power flow or terminal-current equations. Applying the same extra charging to MATPOWER's already-balanced tables creates the predicted imbalance, providing a negative control.

These results identify what the published terminal values contain. Inspecting the specific adapter's export and conversion paths would be necessary to identify the software instruction that produced the difference. The data support a maintainer regression fixture containing electrically equivalent zero and explicit-unity tap encodings, with a charged branch at each encoding. The fixture should grade complex terminal powers and independently check nodal closure.

## Minimal adapter fixture

For the public custom-case form, download [fixture.m](https://raw.githubusercontent.com/SufianTA/PowerAgentBench/7127a06a698e1d04ca2878552b1ade5a412a8638/gridwork-acpf/conformance/forensics/fixture.m) and select it in the [PowerArena uploader](https://powerarena.dev/upload/). The SHA-256 is `b51dbc3e18ca3b0a125fd1e860cd58d0581b88fb170fa4efd850da48367ff3a4`. This is the exact MATPOWER input for the first pinned PowerIO/pandapower trial. The site runs installed solvers on uploaded cases under its [custom-run terms](https://powerarena.dev/terms/).

`unity-tap-case.json` is the same two-bus, two-circuit input in matrix JSON. `unity-tap-expected.json` contains the complete analytic answer. Run an adapter normally and check both branch ends and both bus angles. The slack is 1.03 pu at 30 degrees. The chosen receiving phasor is 0.99 pu at 24 degrees. Demand at bus 2 equals the negative sum of the two receiving-terminal powers. The two circuit rows have identical R, X and B. Their only difference is the raw encoding of unity tap. Each circuit should report sending power of 60.95807408 MW and 14.54699566 MVAr, and receiving power of −60.37085355 MW and −19.74634926 MVAr. The included regression deliberately shifts the angle origin and removes charging from one circuit to verify that the two errors produce distinct diagnostics.

## Native pandapower test

We installed pandapower 3.3.2, converted the analytical fixture with its own `from_ppc`, ran its Newton solver with `runpp`, and read the native bus, branch and external-grid result tables. Four tap encodings (0/1, 1/0, 0/0 and 1/1) were tested both with equal nominal bus voltage bases (230/230 kV) and unequal bases (230/138 kV). The per-unit analytical answer is the same across the variants.

All eight matched the analytical oracle. With equal voltage bases, the converter created two lines. With unequal voltage bases, it created two impedance elements. Both native element classes reported the expected terminal charging at both ends. The largest terminal-component discrepancy was 4.99e−13 pu. This narrows follow-up investigation to the release-specific converter, engine version, configuration, and result export path. Reproducing the exact PowerArena adapter remains a separate test.

```sh
python -m pip install pandapower==3.3.2
python conformance/forensics/pandapower_fixture.py --out pandapower-native.json
```

The native receipt retains package versions, converter-module digest, input digest, native element lookup, both end powers, bus and external grid tables, normalized results, and every metric. [Executed native comparison](https://github.com/SufianTA/PowerAgentBench/actions/runs/51264147061) · [Pinned converter implementation](https://github.com/e2nIEE/pandapower/blob/v3.3.2/pandapower/converter/pypower/from_ppc.py)

## Replaying the PowerIO conversion boundary

The same analytical network took a second path using only public APIs. PowerIO 0.12.5 parsed its MATPOWER source, serialized and restored the balanced-network IR, then emitted `pandapower-json`. Pandapower 3.3.2 loaded that JSON with `from_json_string` and solved it using its native Newton solver. We read the native result tables using the emitted element-ID map. No publisher result entered the solve.

| Source tap encodings | Native elements | Generated charging shunts | Raw discrepancies |
| --- | --- | ---: | --- |
| 0, 1 | line, transformer | 2 | Angle origin and transformer terminal Q |
| 1, 0 | transformer, line | 2 | Angle origin and transformer terminal Q |
| 0, 0 | line, line | 0 | Angle origin |

In both mixed cases, each auxiliary shunt was rated −6 MVAr in pandapower's consumption convention. At the solved voltages the source and receiving shunts drew −6.3654 and −5.8806 MVAr respectively. The transformer result table gives the series-branch flow, while these two contributions appear in the shunt result table, exactly as PowerIO's emission warning describes. Adding the solved shunt results to their own transformer terminals recovers the MATPOWER convention. The discrepancy follows the explicit-unity circuit when circuit order changes.

The native solve used a zero-degree angle origin in all three PowerIO-driven variants. The oracle used 30 degrees at the slack. Accounting for this origin independently and reassembling the applicable auxiliary shunts recovered the oracle in all three cases. The maximum branch-terminal error was 1.39e−15 pu and the maximum angle error was 7.11e−15 degrees. The directly converted native pandapower controls above preserve the original terminal accounting. This isolates a reproducible public conversion-and-reporting mechanism on the fixture. The private PowerArena execution path was not inspected.

Attribution is unique on the mixed fixtures because exactly one source transformer has charging, the two terminals are distinct and there are no original bus shunts. Multiple circuits meeting the same bus require an auditable source-to-auxiliary mapping. An ordinary physical bus shunt must stay separate from source circuit terminal power.

```sh
python -m pip install pandapower==3.3.2 powerio==0.12.5
python conformance/forensics/powerio_pandapower_fixture.py
```

[Public-API experiment](https://github.com/SufianTA/PowerAgentBench/actions/runs/51264561206) · [Exact native values and emitter warnings](powerio-pandapower.json) · [PowerIO transformer charging implementation](https://github.com/eigenergy/powerio/blob/v0.12.5/powerio-tx/src/format/pandapower.rs#L1575-L1600)

## Reproduce

From `gridwork-acpf` with Python 3.12 and network access:

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3 pyarrow==19.0.1
python conformance/forensics/diagnose.py --pins conformance/forensics/publisher-pins.json --output forensics-results.json
```

Thirty-six SHA-256 digests identify the four original files in each of nine publisher bundles (six comparison runs and three matched MATPOWER references). Input case hashes are validated before parsing. Any change in the downloaded release bytes stops the analysis. The case manifests, both terminal values, competing model residuals, raw verdicts, network-wide control results and independent generator-to-branch Q balances are retained in `results.json`.

[PowerArena method](https://powerarena.dev/about/) · [IEEE 118 input](https://github.com/MATPOWER/matpower/blob/8.0/data/case118.m) · [ACTIVSg2000 input](https://github.com/MATPOWER/matpower/blob/8.0/data/case_ACTIVSg2000.m) · [Verified nodal closure run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51263238118)
