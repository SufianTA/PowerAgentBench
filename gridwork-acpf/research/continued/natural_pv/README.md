# Reversing four existing generator records in a published 73-bus network

The original PGLib 73-bus IEEE RTS file has four available generators at bus 101. They share a 1 pu target. Two have limits of 0 to +10 MVAr; two have limits of -25 to +30 MVAr. The file also has three available reference machines at bus 113. We changed only the order of the original four bus-101 records, carrying their metadata and cost rows with them. This is a selected natural example from a prior structural screen.

Native direct pandapower with reactive limits returned **20.0 MVAr** of generation at bus 101 on the original file and **42.5 MVAr** after reversal. Voltage at that same bus changed from **0.921698380 pu to 0.947765243 pu**. The largest oriented branch difference was **11.435324 MVAr** at the receiving end of source branch row 19, from bus 111 to 113. These changes occurred despite identical electrical input values up to generator-row identity.

[Registered comparison](https://github.com/SufianTA/PowerAgentBench/commit/b7c21a162fad6cf852722922345eab1851d8b22e) · [Original published case](https://github.com/power-grid-lib/pglib-opf/blob/dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3/pglib_opf_case73_ieee_rts.m) · [Initial native run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51450366287) · [Repeat with all native reference generator rows](https://github.com/SufianTA/PowerAgentBench/actions/runs/51451350817)

## What each engine actually measured

| Path | Basic fixed-voltage profile | Reactive-limit profile |
|---|---|---|
| Native MATPOWER 8.1 | Both representations converged. Identical voltage magnitudes, all terminal powers and bus-101 generation of 50.972896 MVAr. | Both runs stopped because the solver found no remaining reference or voltage-controlled node. The numerical reference is unavailable. |
| Unmodified native direct pandapower | Both representations matched native MATPOWER on all scored fields. The maximum between-engine terminal difference across the two orders was 5.70e-14 pu. Individual unit Q allocations differed. | Both converged. Reversal changed maximum voltage by 0.026067 pu, terminal power by 0.114353 pu and total bus-101 Q by 0.225 pu. Allocation and switching behavior elsewhere can affect the final network state. |
| Default contributor PV equivalent at cb5bf72a | Prescribed abstention on both files. The three online machines at the reference bus need an explicit slack-P allocation policy. | The same source precondition caused both attempts to abstain before solving. |

A post hoc local check supplies a stronger qualification. Under an ideal common-target plant controller, voltage below 1.0 pu requires total Q to be at the aggregate upper limit. The four online source units have 80 MVAr of upper capability. At the two observed limited states, voltage is below target and upper capability remaining is 60.0 and 37.5 MVAr, respectively. Neither measured state satisfies that local aggregate-regulation condition at bus 101. This test uses the declared source controls and establishes no alternative feasible solution for the whole network. [Voltage regulation and reactive limits](https://www.powerworld.com/WebHelp/Content/MainDocumentation_HTML/Generator_Information_Power_and_Voltage_Control.htm).

Six of twelve attempted native cells produced state vectors. For the limited profile there is an observed dependence on ordering in the direct implementation. Assigning a correct limited solution would require an independent converged reference or another qualification criterion. No source was modified to force either missing baseline to pass.

## Why total power can hide the difference

All entries are MVAr at the same four original unit identities. The numbers were reconstructed from full-precision native generator tables. The two pairs of identical capabilities share the same P dispatch within each pair.

| Path and profile | Source row 1 | Source row 2 | Source row 3 | Source row 4 | Total |
|---|---:|---:|---:|---:|---:|
| MATPOWER basic, either order | 7.767146 | 7.767146 | 17.719302 | 17.719302 | 50.972896 |
| Direct basic, original | 40.972896 | 5 | 2.5 | 2.5 | 50.972896 |
| Direct basic, reversed | 5 | 5 | 2.5 | 38.472896 | 50.972896 |
| Direct with limits, original | 10 | 5 | 2.5 | 2.5 | 20.0 |
| Direct with limits, reversed | 5 | 5 | 2.5 | 30 | 42.5 |

The native converter maps the first available source row at this PV bus to a regulating generator and the other three to static injections. On the original file the regulator has a 10 MVAr upper limit. After reversal its upper limit is 30 MVAr. The unchanged static units have different initial Q values in those two configurations. Their outputs, plus the bound of the active regulator, exactly account for the two observed bus totals. In the basic profile enforcement is disabled, so the direct native per-unit Q may exceed the source rating even while bus and branch readings match MATPOWER. The profile makes no claim of feasible unit-level dispatch.

## Reproduction

The original file SHA-256 is `fe8f15a2391e2c92138b712d146b04c038f0727e8e9220e1c6065507ea12a22c` (46,180 bytes). Octave loads the published function, native runs preserve matching source bus and terminal identities and all generator statuses, and the converter uses original bus-voltage starts. The repeat adds all individually identified native MATPOWER generator readings and its numeric solved bus, generator and branch arrays to the workflow artifact, then reads those arrays back with SciPy. All previously observed numerical values and all fourteen comparison records reproduced exactly in the independent run. The JSON state digests also bind every assessed voltage, terminal and generator reading. For independent review of both available native profiles, use the [manifest and numerical comparisons](natural.json.xz), [full native vectors](states.json.xz), [Octave case and native runner](natural_native.m) and [direct path and comparator](natural.py). The standalone command `python gridwork-acpf/research/continued/natural_pv/verify.py` in the tagged checkout checks the stored state hashes, unit IDs and all fourteen within- and between-engine comparisons. The [workflow](../../../../.github/workflows/gridwork-73bus-natural-generators.yml) includes executable installation and reproduction steps.

This diagnostic is specific to a common-target bus in the selected PGLib file, the pinned direct importer and the declared profiles. It cannot establish the prevalence of this behavior or imply how another importer, including PowerArena's PowerIO route, handles the same source.
