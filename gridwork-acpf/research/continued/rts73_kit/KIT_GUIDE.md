# Reproduce the 73-bus dispatch study

Extract `PowerGrid_RTS73_Study_Kit.zip` and run the following command from the extracted directory with Python 3.10 or later. On Windows, `py -3` can replace `python`.

```sh
python replay_study.py
```

The command works offline. It calculates the energy budget from the original MATPOWER file and reconstructs AC power balances and equipment limits from recorded solver outputs. It checks both derived cases, the 12 warm-start results and 12 matched cold-start results, and the initial Newton voltages across 24 runs. It also calculates the compatible reactive output of each of the 99 online machines at its bus's solved total. Use `--json` to obtain the summary.

The original native result files have exact byte digests. Recomputed floating-point summaries allow 2e−12 absolute or 2e−14 relative difference across Python interpreters. Source identities, discrete decisions and exact-decimal allocations must match. The native AC study used its published physical tolerances, including 1e−6 pu for balance and flow comparisons. This command rechecks archived native states. To execute new power flows, load an included case into MATPOWER or use the linked native workflows.

## Three files to try on another solver

| File inside `cases/` | What the input tests |
|---|---|
| `pglib_opf_case73_ieee_rts.m` | The unchanged public OPF benchmark. Holding its listed non-reference active dispatch fixed leaves at least 1,696.5 MW of demand above the available reference-unit capacity before losses. An OPF can change the listed dispatch. |
| `rts73_redispatched.m` | The same network and demand, with online generators and voltage setpoints set to the independently verified AC OPF state. |
| `rts73_redispatched_reverse.m` | The same new dispatch after reversing the four generators at bus 101 and their costs. Compare results by original machine identity and bus aggregate. |

To screen another literal MATPOWER v2 input, run `python code/screen.py path/to/case.m`. A certified shortfall concerns the fixed schedule and the checker's stated active-power assumptions. An inconclusive result leaves feasibility open.

## Check how much the grid determines about one generator

The three machines at bus 123 supplied approximately 24.7946274 MVAr in total. Their third machine differed by 3.3421 MVAr between native AC OPF and native power flow. With independent rectangular reactive limits at fixed active dispatch, that machine can supply any value from −25 to 124.7946274 MVAr at the same exact bus total. The replay constructs both endpoint allocations and checks the resulting whole-network states. To use the same calculation on this or another bus, supply one pair of limits per online unit.

```sh
python code/intervals.py --total 24.7946274070148163 --unit -50 80 --unit -50 80 --unit -25 150
```

## Reproduction and attribution

The study used the IEEE Reliability Test System in PGLib-OPF v23.07. The upstream input and derived cases retain the dataset header and CC BY 4.0 attribution. See `cases/PGLIB_LICENSE.txt` and `cases/CASE_GUIDE.md`. The recorded numerical runs used MATPOWER 8.1 and a pinned pandapower converter.

[Source benchmark](https://github.com/power-grid-lib/pglib-opf/blob/dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3/pglib_opf_case73_ieee_rts.m) · [Native witness and independent repeat](https://github.com/SufianTA/PowerAgentBench/blob/2e6afc8298c377a1e8dd527e845f66187acf7a0e/gridwork-acpf/research/continued/redispatch_control/README.md) · [Cold starts and native rerun](https://github.com/SufianTA/PowerAgentBench/blob/d9089dec4e15030edbda4a4dfc2b65a232a07633/gridwork-acpf/research/continued/redispatch_control/cold_start/README.md) · [Allocation bounds](https://github.com/SufianTA/PowerAgentBench/blob/5ca43a181bf7eeab8ae4d0c23af65f9c30410127/gridwork-acpf/research/continued/redispatch_control/allocation/README.md) · [66-file dispatch screen](https://github.com/SufianTA/PowerAgentBench/blob/ff982c4273742a8f0331944ead7456448dafc93c/gridwork-acpf/research/continued/dispatch_screen/README.md)
