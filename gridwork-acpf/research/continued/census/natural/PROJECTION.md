# Native transformer and impedance availability in the direct importer

The original held-out experiment exhausted or rejected all seven full comparisons. Its two converged sources reached an original-branch service disagreement during projection. This post hoc investigation is limited to those two files. It supplies an additional two-line candidate patch after identifying where the native exporter stopped. [Original registered study and missing outcomes](README.md) · [Diagnostic protocol](PROJECTION_PROTOCOL.md)

## What the native importer did

In the tested upstream development revision, the line constructor receives the MATPOWER BR_STATUS field. The transformer and impedance constructors use their default service state. On a three-class synthetic parallel-circuit control, changing the tested line from enabled to disabled matched physically removing it. Stock transformer and impedance elements remained in service with an offline source row. For the impedance control, the unmodified offline case converged at 0.9897357411 pu while physical removal gave 0.9754490199 pu. With the service patch the offline element had zero terminal P/Q and gave the removed-network voltage in all three classes. Thirty-six bounded synthetic solves include every enabled/disabled/removed case across four builds. These are repeated measurements on three small configurations.

The patch supplies the original BR_STATUS flags to the two existing bulk constructors. The four comparison arms were unmodified software, generator-role fix only, service fix only and both. All public inputs, initial states, dispatches, profiles, case identities and the native reference were held fixed. The two real networks' mismatches were transformers. The separate impedance result comes from the direct synthetic control. [Pinned upstream constructor code](https://github.com/e2nIEE/pandapower/blob/9860f086ccfa9b3a578b5a7c5c6a536e832fa183/pandapower/converter/pypower/from_ppc.py#L365) · [Applicable patch](branch-status.patch)

## Results on original files

| Input and build | Wrong branch service flags | Max bus magnitude gap (pu) | Max oriented terminal P/Q gap (pu) |
|---|---:|---:|---:|
| Poland 2,736sp, stock | 4 | 0.02645934 | Source projection rejected |
| Poland, generator fix alone | 4 | 0.00488449 | Source projection rejected |
| Poland, service fix alone | 0 | 0.02633092 | 2.92584855 |
| Poland, both fixes | 0 | 1.63e-13 | 5.64e-12 |
| EPIGRIDS 7,336, stock | 2 | 0.00013457 | Source projection rejected |
| EPIGRIDS, generator fix alone | 2 | 0.00013457 | Source projection rejected |
| EPIGRIDS, service fix alone | 0 | 2.14e-14 | 7.69e-12 |
| EPIGRIDS, both fixes | 0 | 2.14e-14 | 7.69e-12 |

Errors are absolute differences from native MATPOWER 8.1. Voltage coverage was 2,736 and 7,336 buses in every arm. Terminal coverage in each passing projection was 14,016 and 46,084 P/Q components respectively. The unmodified converter energized four offline transformers in Poland and two in EPIGRIDS. A service correction alone restores the equipment flags on Poland while the generator control discrepancy remains. The EPIGRIDS negative has no offline-first regulated bus. Its service-corrected voltages and terminal results match under both generator build settings.

The two source files were selected from failed checks. This subset identifies two mechanisms and a candidate correction on a pinned direct importer. It does not establish the frequency of branch-service failures or characterize PowerArena's distinct PowerIO route. Upstream issue 2557 discusses impedance/transformer classification in related converter versions; this experiment makes no priority claim about original branch-status handling. [Earlier upstream discussion](https://github.com/e2nIEE/pandapower/issues/2557)

## Reproduce

Run `python verify_projection.py` in this directory to recheck the numerical receipt with the standard library. The native workflow rebuilds the unchanged source, reproduces both failure modes, applies each single patch independently and then applies both. [Native CI and downloadable receipts](https://github.com/SufianTA/PowerAgentBench/actions/runs/51451023353) · [Full public rows and synthetic observations](projection.json) · [Diagnostic code](projection.py)
