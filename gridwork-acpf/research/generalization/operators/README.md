# Measuring a converter's oriented branch current operators

A solved voltage state gives only one input to a branch current model. This command instead sends two algebraic voltage inputs to a software current evaluator and recovers the coefficients for every identified branch terminal. A third input checks prediction. This applies to a fixed, local, two-terminal complex-linear operator in a balanced AC network. These probes are numerical test vectors. They do not require dispatching a physical grid or solving a load flow.

## Run the portable kit

Download the PowerGrid_Branch_Operator_Kit.zip asset from the generalization research release and extract it. The source-agnostic CLI, controls and measurement-uncertainty reviewer run on the standard Python library. For the pinned pandapower integration install the included requirements in a Python 3.12 virtual environment, then run `python native_operator.py case.json --arm stock --check-solved`. Without `--check-solved` it performs only numerical operator evaluations. Use `--arm metered` to test the archived contributor adapter.

If the provider can bound the absolute error in each measured complex terminal current, supply that bound to the optional robust reviewer: `python uncertainty.py review demo/source.json demo/measurements.json --current-error-pu 1e-8`. Its conclusion is conditional on that error model, branch identity, and a fixed linear response. [Derivation and falsification tests](UNCERTAINTY.md).

## Reproduce the parallel-branch counterexample

From this directory (Python 3.10+):

```sh
python controls.py demo
python operators.py plan demo/source.json
python operators.py review demo/source.json demo/measurements.json
```

The example swaps the series impedances on two physically distinct parallel circuits. The bus admittance matrix is unchanged, even under arbitrary voltages. At flat voltage neither branch carries any current. Nevertheless the oriented branch current coefficients are wrong by 5 pu on both rows. The program returns `different` and exit 1. Reordering the input response records leaves the result unchanged, provided each retains its original row ID and terminal orientation. Correct external circuit identity is an input assumption. A physically indistinguishable UID permutation cannot be inferred from labels alone.

## Protocol for another evaluator

Generate `plan.json` with `python operators.py plan case.json -o plan.json`. The case has MATPOWER v2 bus/gen/branch arrays. Record both complex terminal currents in per unit on the original case base for each requested complex bus-voltage vector; positive current enters the branch from its terminal bus. Include the plan digest and each original row number and its directed endpoints. See `demo/measurements.json` and the `observations` helper. Use `python operators.py review case.json observations.json` to evaluate. JSON complex values are [real, imaginary]. A source shunt meter that represents branch charging must be included at the original branch boundary, with source base and native signs reconciled.

The native adapter, `native_operator.py`, consumes pinned pandapower 3.5.6 compiled matrices, handles source/native branch orientation and derives the charging contribution from the change in native compiled bus admittance when the individual meter is disabled. The native trial compares the recovered coefficients with directly available native branch matrices, and compares predicted powers with an independently solved native run. The native reader requires verified one-to-one row, endpoint and bus identities and a fixed tap. The generic exchange reader uses only the Python standard library.

## Identification and limits

Write a terminal current as `I = a Vf + b Vt`. The first test vector uses Vf=Vt=1, giving s=a+b. The second uses distinct unit phasors zf and zt at the two endpoints, giving w=a zf+b zt. Thus `a=(w−s zt)/(zf−zt)` and `b=s−a`. Repeat for the other terminal. A deterministic proper coloring ensures distinct endpoint phasors simultaneously throughout the network. With K equally spaced colors the minimum edge separation is at least 2 sin(π/K). Coloring more buses does not itself require more measurements. This is elementary linear system identification; we make no priority claim for the algebra.

For an exact fixed complex-linear model, if both source-to-native coefficient differences at one end are da and db, and both voltage magnitudes are ≤Vmax, the absolute complex apparent-power error there is at most baseMVA × Vmax² × (|da|+|db|). The default implementation reports this quantity for **estimated** coefficients. Finite precision, uncertain row identities, off-terminal couplings, affine current sources, changes of control state and voltage-dependent devices require separate treatment. A third test can detect some violations of linearity. Even a perfect third prediction cannot establish linearity of an unknown evaluator. A French solved voltage exceeded 1.1 pu, so the illustrative 1.1 pu envelope does not apply to that entire solved state.

## What the native trial showed

| Source | Ordinary 3.5.6 mismatched rows | Metered adapter mismatched rows | Flat-only rows in the two arms |
|---|---:|---:|---:|
| IEEE 39 | 0 | 0 | 0 / 0 |
| IEEE 300 | 16 | 0 | 16 / 0 |
| French 1,888 | 168 | 0 | 168 / 0 |

Threshold 1e−8 pu in each complex coefficient. The largest discrepancy between recovered and directly read native coefficients across the six compilations was 2.73e−12 pu. The French ordinary importer failed its separate nonlinear solve, yet its compiled branch model could still be assessed. Across the five successful solves, the largest error between reconstructed terminal powers and independently retrieved native powers was 3.92e−10 MVA. **The flat probe found the same rows in all six real compilations.** Direct coefficient access also found all mismatches; it is the simpler baseline when exposed. Additional information from the second probe was demonstrated on the designed parallel exchange and in reconstructing the complete local operators. These measurements do not establish superior detection prevalence on real data, runtime savings or an unqualified full-grid equivalence guarantee.

[Prospective analysis protocol](PROTOCOL.md) · [Native measurements](ledger.json) · [CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51432975620) · [MATPOWER branch equations](https://matpower.app/manual/matpower/Branches.html)
