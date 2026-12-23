# Reproduce the 73-bus dispatch study

Extract `PowerGrid_RTS73_Study_Kit.zip` and run the following command from the extracted directory with Python 3.10 or later. On Windows, `py -3` can replace `python`.

```sh
python replay_study.py
```

The command works offline. It calculates the energy budget from the original MATPOWER file, reconstructs AC power balances and equipment limits from archived solver outputs, checks both modified input files against the original network and solved dispatch, and compares all 12 stored warm-start power-flow outputs. Use `--json` to obtain the numerical summary.

## Three files to try on another solver

| File inside `cases/` | What the input tests |
|---|---|
| `pglib_opf_case73_ieee_rts.m` | The unchanged public OPF benchmark. Holding its listed non-reference active dispatch fixed leaves at least 1,696.5 MW of demand above the available reference-unit capacity before losses. An OPF can change the listed dispatch. |
| `rts73_redispatched.m` | The same network and demand, with online generators and voltage setpoints set to the independently verified AC OPF state. |
| `rts73_redispatched_reverse.m` | The same new dispatch after reversing the four generators at bus 101 and their costs. Compare results by original machine identity and bus aggregate. |

To screen another literal MATPOWER v2 input, run `python code/screen.py path/to/case.m`. A certified shortfall concerns the fixed schedule and the checker's stated active-power assumptions. An inconclusive result leaves feasibility open.

## Reproduction and attribution

The study used the IEEE Reliability Test System in PGLib-OPF v23.07. The upstream input and derived cases retain the dataset header and CC BY 4.0 attribution. See `cases/PGLIB_LICENSE.txt` and `cases/CASE_GUIDE.md`. The recorded numerical runs used MATPOWER 8.1 and a pinned pandapower converter.

[Source benchmark](https://github.com/power-grid-lib/pglib-opf/blob/dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3/pglib_opf_case73_ieee_rts.m) · [Native witness, methods, measurements and rerun workflow](https://github.com/SufianTA/PowerAgentBench/blob/5fe1af263fef95208e78118e68f37811bacaa32f/gridwork-acpf/research/continued/redispatch_control/README.md) · [Dispatch screen across the 66-file original corpus](https://github.com/SufianTA/PowerAgentBench/blob/ff982c4273742a8f0331944ead7456448dafc93c/gridwork-acpf/research/continued/dispatch_screen/README.md)
