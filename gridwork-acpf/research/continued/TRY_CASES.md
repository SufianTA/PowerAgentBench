# Try the reactive-sharing cases

These eight small, public MATPOWER v2 files describe a lossless two-bus system at four reactive loads. At each load the two files AB and BA describe exactly the same electrical system and differ only in the order of the two available units. A supplies 15 MW and B supplies 25 MW. Aggregate capabilities are unchanged. Each file has the exact bytes previously executed by native MATPOWER 8.1.

1. Extract the ZIP. In [PowerArena's custom runner](https://powerarena.dev/upload/) upload one case at a time. Select the reactive-limit AC profile if available, then select MATPOWER and pandapower. Use the same profile in both submissions.
2. To try the two preselected mixed-order uploads, use `q30_ab.m` and `q30_ba.m`. With reactive limits enabled, independent MATPOWER predicts 1.0316407745 pu at bus 2 and 5/40 MVAr for units A/B in both orders. With limits disabled the expected voltage is 1.04 pu. Keep these two profiles distinct.
3. Download the platform result bundle and retain the input, its digest, reported solver settings, normalization, completeness and platform verdict. Compare bus 2 voltage, both P/Q terminal readings and total generation. To compare source-machine outputs, map A/B by their unchanged 15/25 MW schedules, since the source row numbers differ between files.
4. `native-matpower.json` contains reference outputs and input digests for all 16 case/profile runs. Voltages are pu, angle degrees and terminal powers MW/MVAr in original branch orientation. The local numerical route and the public service are separate observations.

[Study protocols and latest hosted evidence](https://github.com/SufianTA/PowerAgentBench/tree/gridwork-acpf-solver-v1/gridwork-acpf/research/continued/powerio)
