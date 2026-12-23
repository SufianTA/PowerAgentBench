# Which generator can supply the bus's reactive power?

At bus **123** of the redispatched PGLib RTS-73 witness, MATPOWER AC OPF assigned **31.920083044703535 MVAr** to original generator row **33**. All four native fixed-PF observations assigned **35.262206424923086 MVAr** to the same row. This **3.342123380219551 MVAr** gap was the largest across all 99 online source units. How much does the original network actually constrain that individual reading?

| Original generator row | Source Q limits (MVAr) | OPF Q (MVAr) | Native PF Q (MVAr) | Feasible Q at the OPF bus total (MVAr) |
|---:|---:|---:|---:|---:|
| 31 | [−50, 80] | −3.5627278188443587 | −5.233789512914274 | [−50, 80] |
| 32 | [−50, 80] | −3.56272781884436 | −5.2337895129142735 | [−50, 80] |
| 33 | [−25, 150] | 31.920083044703535 | 35.262206424923086 | [−25, 124.7946274070148163] |

The OPF bus total was **24.7946274070148163 MVAr**. The native PF bus total was **24.7946273990945385 MVAr**, lower by **0.0000000079202778 MVAr**. Keeping the PF reading on row 33 and moving just this residual onto row 31 gives an alternative at the **exact OPF bus total**.

```text
Original generator rows        31                    32                    33
Alternative Q (MVAr)          -5.2337895049939962     -5.2337895129142735    35.262206424923086
```

Replacing only those three Q values in the OPF state passes the original network's independent AC feasibility checker. The lower endpoint for row 33 is attained by (80, −30.2053725929851837, −25). The upper endpoint is attained by (−50, −50, 124.7946274070148163). Both complete states also pass the same checker, including both ends of every branch, bus balances, original generator and voltage limits, and thermal and angle limits. Its declared tolerances are 1e−6 pu and 1e−5 degrees. [Original witness and source provenance](../README.md) · [Complete measurements and endpoint checks](allocation.json)

## Projection and attainment

Let each online unit have a continuous, independent interval [lᵢ,uᵢ]. Fix its bus total to Q. A feasible allocation exists exactly when Σlᵢ ≤ Q ≤ Σuᵢ. For each unit i its tight interval is

```text
lowerᵢ = max(lᵢ, Q − Σⱼ≠ᵢ uⱼ)
upperᵢ = min(uᵢ, Q − Σⱼ≠ᵢ lⱼ).
```

For a proposed qᵢ the remaining units must provide Q − qᵢ. Their attainable totals fill the interval from the sum of their lower bounds to the sum of their upper bounds. Start the remaining units at their lower bounds, then distribute the residual in order up to each upper bound. This constructs an allocation for every value in the projected interval, including both endpoints. Coordinates from different intervals must still sum to Q.

The RTS-73 analysis fixes active generation, bus voltages and all other source fields. Its generator records contain the ten standard rectangular-bound fields and its costs have one active-power row per generator. The AC balance equations depend on the sum of Q at each bus. Equipment-specific sharing laws, nonrectangular capabilities, droop, and coupled constraints require further inputs. These bounds describe compatible simulated allocations at this one operating point. They do not identify an individual machine's actual output.

## Use on a bus of your own

The standalone command needs Python 3.10+ and its standard library. Repeat `--unit LO HI` for each online unit in source order. Use the same unit for Q and every bound. The optional `--pin N Q` fixes a one-based unit ordinal for the example allocation. The reported coordinate intervals describe the original unpinned problem.

```sh
python intervals.py --total '24.7946274070148163' --unit -50 80 --unit -50 80 --unit -25 150 --pin 3 '35.262206424923086'
```

This returns the three ranges in the table and one feasible allocation of (39.5324209820917303, −50, 35.262206424923086). An infeasible total returns JSON with `"feasible": false` and the aggregate bounds. The program reads finite decimal inputs as exact fractions. Quoting decimals preserves the input strings in shells that parse numeric literals.

## Reproduce the archived measurement

From this directory in the research checkout, run

```sh
python analyze.py
python -m unittest discover -s .
```

The first command replays the parent witness and registered comparisons from [evidence.json.gz](../evidence.json.gz), aligns native outputs to original generator-row IDs, and checks every group allocation against its own total and limits. It compares its complete results against [allocation.json](allocation.json). Across 33 online-generator buses (21 with multiple units), the largest difference in any bus Q sum across the OPF/PF pairs was **0.00000029870159 MVAr**. All four native observations passed the original electrical comparison, including voltages, slack-relative angles and terminal powers. They cover basic and simultaneous Q-limit PF for original and reversed bus-101 order at the same fixed witness. The declared digits are exact arithmetic on archived decimal readings. Network replay uses floating-point arithmetic and the tolerances above.

Source case SHA-256: `fe8f15a2391e2c92138b712d146b04c038f0727e8e9220e1c6065507ea12a22c`. Archived evidence SHA-256: `4e0fd2b4eed5aedffbce28f57e727a9cc9047118e137d2451f850f8f84b28c40`. [Pinned native execution](https://github.com/SufianTA/PowerAgentBench/actions/runs/51453228187)
