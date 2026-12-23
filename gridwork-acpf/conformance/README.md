# AC power-flow conformance by equivalent cases

These tests ask whether an engine returns the same physical operating point after a change that preserves the AC equations. Each engine supplies its own baseline. The suite runs on the public 9-, 14-, and 118-bus PYPOWER cases with fixed controls and unconstrained generator reactive power.

| Transformation | Change to the input | What is compared |
| --- | --- | --- |
| Bus identity | Relabel buses with nonconsecutive IDs and reverse the bus table. Update generator and branch references. | Voltage phasors and total generation at each mapped bus, and both powers on every mapped branch. |
| Branch order | Shuffle all circuit rows with a recorded source-to-target permutation. | Compare each circuit with its own target row, including parallel circuits. |
| Voltage angle reference | Add 31.75 degrees to all starting angles including the slack. | Subtract the shift, wrap the angle difference, then compare magnitudes, angles, generation and terminal powers. |
| Parallel circuit split | Replace one pi branch with two parallel copies. Each has double the series impedance, half the charging susceptance and half the ratings. Preserve tap and phase. | Compare the summed P and Q at the two sending terminals and at the two receiving terminals. All other elements retain one-to-one mappings. |

Absolute limits are 1e-7 pu in voltage magnitude, 1e-5 degrees in angle, and 1e-6 pu on the system base for the real and reactive components of generation and terminal powers. The result identifies the worst component and its source bus or circuit for each metric. An unconverged trial or malformed mapping fails explicitly.

## Run the published suite

From the `gridwork-acpf` directory:

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3 PYPOWER==5.1.19
python conformance/suite.py --fixtures conformance_fixtures --out conformance_results.json
```

The workflow runs Gridwork and PYPOWER independently on 24 engine/case/transformation combinations. It also corrupts a voltage magnitude, angle, generator active power, receiving-terminal reactive power and circuit correspondence for each engine. The negative controls pass only when the intended check detects the injected error.

## Test another engine

1. Use a downloaded `solver-neutral-conformance` workflow artifact, or export the fixtures with the command above. In a case directory, run your engine on `base.json` and the selected transformed input, such as `parallel_split.json`. Inputs use MATPOWER matrix columns.
2. Export each result as a JSON object with `converged`, ordered `bus_ids`, aligned `vm_pu`, `va_deg`, and `generation_by_bus_mva` arrays, and ordered `branch_from_mva` and `branch_to_mva` arrays. Each power entry is a two-element [MW, MVAr] array. Sum online generators by bus, using a zero pair for a bus without generation. Both branch powers are positive into the branch. Align terminal rows to the original fixture input row order through the engine adapter.
3. Run the standalone standard-library grader with the fixture's system base. A nonzero exit code indicates failed checks or invalid evidence.

```sh
python conformance/grade.py my-base-result.json my-split-result.json conformance_fixtures/case14/parallel_split.map.json --base-mva 100
```

The grader validates bus and circuit correspondence counts before comparing values. It supports split circuits with several target rows per original circuit. The per-case manifest records every source row, including the identity of each parallel circuit. Incorrect mappings between electrically identical circuits can be numerically indistinguishable, so adapters must establish circuit identity from input metadata.

The run measures representation invariance at the solved operating point. Different roots, convergence limits and adapter errors can all produce failures and require investigation. Passing this suite establishes consistency on these fixtures. Testing dispatch optimization, dynamic response and inequality-constrained control requires separate experiments.

Original fixture sources and case-specific notices are included in the generated evidence package. [PYPOWER source](https://github.com/rwl/PYPOWER)
