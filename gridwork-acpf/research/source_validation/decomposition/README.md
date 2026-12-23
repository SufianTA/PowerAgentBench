# AC branch terminal attribution

Given a pair of AC power-flow results for the same case, this command identifies how much of each reported flow difference is explained by the two voltage states. It also calculates each export's own residual against the source branch equations. Both directed ends of every source branch are checked in MW and MVAr. Python 3.10+ and its standard library are sufficient.

## Run on a PowerArena result

Download and unpack [PowerGrid_Terminal_Attribution.zip](PowerGrid_Terminal_Attribution.zip). From the extracted folder:

```sh
python compare-export.py results.zip original.m matpower pandapower --output pair.json
```

For a single export-wide source verdict on every solver, use `python review-export.py results.zip original.m`. Both commands use the qualified literal bus-name reader v1.1.0.

The original uploaded MATPOWER file must match the PowerArena receipt byte for byte. The two solver names must be distinct and must match the manifest. The included bridge checks run association, identities, units, converged status, provenance and exporter format (PowerIO 0.12.5). Use a new output filename to preserve earlier results. Source and solver files stay on the machine. A receipt with status `compared` means the terminal computation ran. The full original-source decisions are retained separately. Exit code 2 denotes an unavailable comparison or an invocation/output error.

To try a small working example with reordered CSV rows and one known discrepancy:

```sh
python make-example.py demo
python compare-export.py demo/results.zip demo/teaching.m reference altered-export
```

The receiving terminal on original parallel branch 2 carries a +2.5 MVAr error in the altered export. Both states have identical voltages. The signed reported difference (reference minus altered) is −2.5 MVAr.

## Run on two normalized states

```sh
python compare-states.py case.json solver-a.json solver-b.json --rows --output components.json
```

Provide the same MATPOWER v2 source with positive baseMVA, original bus IDs and conventional branch rows. Each converged state supplies `bus_ids`, `vm_pu`, `va_deg`, `branch_from_mva` and `branch_to_mva`. Every branch value is an ordered [MW, MVAr] pair in **original source branch row order**. Source row identity and orientation are the normalizer's responsibility in this entry point. Use the archive entry point for PowerArena CSVs. A global voltage-angle rotation has no physical effect on a terminal flow. The tool checks finite inputs and rejects incomplete vectors and unsupported source extensions.

## Interpretation

For one branch end and quantity let F be the exported component and H(V) the component from the source complex pi model. With left engine A and right engine B the reported difference is exactly

```text
F_A − F_B = [H(V_A) − H(V_B)] + [F_A − H(V_A)] − [F_B − H(V_B)].
```

The three bracketed terms are reported as `state_term`, `left_export_residual` and `right_export_residual`. The default receipt identifies all signed terms at the worst reported gap and independent maxima for each term across the complete network. The maxima can occur on different rows. Opposite contributions can cancel. Identical erroneous exports can have zero reported difference. Inspect both residuals and use `--rows` for all components. Values above 0.001 MW or MVAr are counted descriptively. The historical transfer study used a different threshold of 0.001 per unit. A small residual demonstrates local consistency with the supplied branch model and phasors. It cannot establish that a solver selected the intended controls or that the phasors solve every nodal equation.

## Account for export precision

If a solver rounds results for display, pass the full rounding increments from its documented export format. For example, append `--right-resolution 0.000001 0.001 0 0` for a right-hand state with six decimals of voltage magnitude, three decimals of angle, and full-precision P and Q. The left and right settings are independent. With `--rows`, the output includes a conditional lower bound for each terminal coordinate. Use this only when the stated resolutions and round-to-nearest rule are justified.

Rounding the stored French 2,848-bus voltage states to those increments, while leaving branch powers untouched, produced an apparent discrepancy as large as **24.34671 MW**. All 15,104 components fell within their precision envelopes. Adding a distinct 2.5 MW terminal error to that rounded export left exactly one component beyond the envelope, with a lower bound of 2.46032 MW. Truncation, uncertain source parameters and incorrect row identities require different error models. The derivation and its assumptions are in [PRECISION.md](PRECISION.md).

## Measured results

The frozen analysis covered all 27 primary paired conditions from the earlier three-network native transfer study. Across 270,000 oriented scalar comparisons, five pairs had a peak above 0.001 MW or MVAr. All five gaps were explained by the solved voltage states to numerical precision. Neither solver produced any individual terminal residual over threshold. The largest single residual was 1.57e−9 in the corresponding physical unit. At original Polish branch row 2983, receiving end, MATPOWER minus PowerGrid was +6.630355791262 MVAr. The voltage states predicted +6.630355791242 MVAr. The full control verdict was indeterminate for both engines in 18 of 27 pairs. The terminal calculation succeeded in all 27. Three exploratory pairs and three French replays are reported separately in `ledger.json`.

A retrospective application to three actual PowerArena custom exports is in `hosted-derived.json`. On the two-bus example the right export accounted for +6.36540 MVAr residual and the two voltage states accounted for less than 8e−14 in any branch component. On the 57-bus reduced-Q case the −0.52398 MVAr MATPOWER/pandapower gap at branch 18 was reproduced by the phasors, while the receiving-end export residuals were below 4e−13 MVAr. Two sources of disagreement therefore require different investigations. RTS24 served as an agreement control. The public file reports derived quantities. Reproduction of those specific hosted runs requires access to the corresponding source and downloaded export. The primary native replay and the synthetic example are publicly reproducible.

## Reproduce the native archive analysis

From a checkout, download and unpack the published [transfer evidence](https://github.com/SufianTA/PowerAgentBench/releases/download/powergrid-diagnostic-research-v1.0.0/Native-Reference-Transfer-Evidence.zip). Retain the source notices. Retrieve the [original MATPOWER 8.1 Polish case](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/data/case2746wop.m). The previously published restore script rebuilds the exact source matrices and verifies their digests before reuse.

```sh
python gridwork-acpf/research/diagnostic_extension/transfer/restore_polish.py case2746wop.m EVIDENCE/archives RESTORED
cd gridwork-acpf/research/source_validation/decomposition
python study.py RESTORED_ABSOLUTE_PATH EVIDENCE_ABSOLUTE_PATH/archives --output replay.json
python verify_replay.py ledger.json replay.json
python -m unittest discover -v
```

`study.py` checks each source, native state, complete original HTTP request digest and decision, and independently recovers the previously released peak gap. The source-state calculation uses rectangular complex currents. A second implementation in `corroborate.py` uses source-side series currents and reproduced every materiality count for 357,480 coordinates across the primary, exploratory and replay groups. The regression tests check the terminal equations against separately implemented scalar polar equations with positive and negative phase shifts, off-nominal taps, series compensation, charging, reversed orientation and off-line devices. `PROTOCOL.md` records the outcome definitions frozen before this secondary analysis. The primary observations come from three benchmark networks studied repeatedly under different loads and control policies.
