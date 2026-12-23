# Parallel reference generators on the original 73-bus IEEE RTS input

A separate, opt-in wrapper adds the first-online active-power convention at one reference bus to the frozen fixed-dispatch PV equivalent. The original adapter still abstains on this source. On the basic profile the wrapper restored agreement with MATPOWER 8.1 on every one of 99 original generator P/Q rows, both for the original generator table and for reversal of the four existing machines at PV bus 101. Under enforced Q limits, the original reference could not supply the required reactive power. The wrapper abstained on both representations. [Protocol](PROTOCOL.md) · [Code and assumptions](SCOPE.md) · [Executed native workflow](https://github.com/SufianTA/PowerAgentBench/actions/runs/51451366490)

## Prediction and test

The source is PGLib-OPF v23.07 case73, SHA-256 `fe8f15a2391e2c92138b712d146b04c038f0727e8e9220e1c6065507ea12a22c`. It has 73 buses and 120 branches on a 100 MVA base. At reference bus 113, source rows 12–14 each schedule 133 MW with a 0–80 Mvar range. The fixed-dispatch study preserves all original numerical bus, generator and branch rows and the registration reverses only bus 101, independently aligning the rows to the original source identities. Native MATPOWER loads the original .m. The converter projection uses its power-flow matrices and drops OPF bookkeeping and legacy area assignments. This study was selected after the structural census identified the multi-unit reference.

| Basic profile, largest component over original network | Direct conversion | Opt-in equivalent |
|---|---:|---:|
| Maximum voltage-magnitude difference (pu), worse of two representations | 5.56e-16 | 5.56e-16 |
| Maximum slack-relative angle difference (degrees) | 2.28e-13 | 2.56e-13 |
| Maximum oriented branch terminal difference (pu) | 4.10e-14 | 5.29e-14 |
| Maximum original unit P difference (pu) | 1.82e-14 | 7.28e-14 |
| Maximum original unit Q difference (pu) | **3.29253** | **6.74e-14** |

The direct importer's largest unit-Q discrepancy came from generator row 49 at bus 215 (345.081 versus 15.828 Mvar). At the reference itself, MATPOWER returned 141.820 Mvar per unit. Direct conversion returned 345.460, 40 and 40 Mvar on the original order. The optional allocation returned 141.820 for each unit. The reference total, bus voltages and oriented flows already agreed. This result concerns reconstruction of MATPOWER's per-machine allocation convention.

MATPOWER assigned 2333.428 MW to the first reference row and the scheduled 133 MW to each of the other two. The wrapper reproduced this rule. The first output exceeds that machine's source Pmax of 197 MW, and every 141.820 Mvar exceeds its 80 Mvar maximum. An unconstrained fixed-dispatch power-flow result here cannot be read as a feasible operating dispatch.

## Why the limits-enabled result abstains

Aggregate reference Q capability is 0–240 Mvar. The observer measured aggregate reference demand of 425.460, 483.503 and 484.917 Mvar at successive native control stages for each ordering. All exceed the source capability. The wrapper refuses to return an in-profile unit result. MATPOWER itself failed to retain a reference or regulated node. Thus there is no native limits-enabled reference against which to claim numerical accuracy. The direct importer did converge under its own reference convention, yielding 616.658 and 589.606 Mvar at the same reference bus in the original and reversed inputs. Its largest voltage-magnitude and terminal-power changes between representations were 0.02607 pu and 0.11435 pu respectively.

The bounds check is opt-in and fail-closed. In limits-enabled mode, an absent trace, a changed reference, an intermediate bound crossing, or an inconsistent final reference observation causes abstention. The original PV equivalent remains pinned byte-for-byte to SHA-256 `9eb0dcb5b16d062611efed4ebc30bc2a13ffffbbd8ba7602b01d9dba58716561`. The seven focused mapping tests cover both online reference orderings, offline units, zero-width limits, capability ambiguity and the control trace.

## Verify and reuse

Run `python reference_endpoints.py` here to rebuild all twelve attempt records and fourteen comparisons from [complete compressed states](states.json.gz). [Stored endpoints](endpoints.json) include both native missing-reference errors and the full observed reference-Q histories. Use `python -m unittest discover -s . -v` in this directory to exercise the wrapper's mapping and abstention tests. See [the API and examples](SCOPE.md) for integration.

The separate natural-group study ran the direct converter and MATPOWER on the same files. Its independent [native run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51451350817) reproduced both basic MATPOWER states exactly for all recorded bus magnitudes, terminal P/Q and generator P/Q. On the four common direct states the largest differences across independent runs were 2.11e-15 pu voltage magnitude and 4.56e-12 MW/Mvar terminal power. Run `python crosscheck.py /path/to/natural.json.xz /path/to/states.json.xz` to repeat this binding and numeric comparison. Independent automation and a shared open solver are not an outside maintainer's adoption or independent validation of field data.
