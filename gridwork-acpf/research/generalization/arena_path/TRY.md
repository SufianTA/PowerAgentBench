# Try the four generator-order cases

Unzip **PowerArena_Generator_Order_Cases.zip**. Each `.m` file defines a public synthetic three-bus network. The two files beginning with `pv_` represent one physical system. The two beginning with `ref_` are another pair. In each pair the only electrical-data change is the order of two generator records at the same bus. One machine is offline and the other is available.

1. Open [PowerArena's custom case runner](https://powerarena.dev/upload/) and submit one extracted .m file per run. Select the basic AC power-flow profile and the MATPOWER and pandapower engines when those options are available.
2. Keep each original input and download its result bundle. Record the software versions and any input normalization or rejection. A missing or unsolved run has no numerical comparison.
3. Within each pair, compare voltage magnitudes by original bus and P/Q by original branch and terminal. For the generator tables, compare online generation summed by bus since the raw source rows have been permuted. For these inputs the physical voltage and terminal-flow differences should be within 1e-6 pu. For terminal differences in MW or MVAr divide by the 100 MVA case base.
4. `offline-reference.json` contains native MATPOWER and the public PowerIO-to-pandapower results from the pinned offline experiment, the ordered terminal arrays, source SHA-256s and native device mappings. The terminal arrays follow the order P-from, Q-from, P-to, Q-to. Compare each engine against its own output on the other representation and, separately, against the included MATPOWER reference.

The PowerIO 0.12.5 route passed both permutations in the offline experiment. The direct pandapower importer used by other workflows followed a different code path and failed the offline-first control on the tested revisions. These files are suitable for a platform regression test. Submitting them exercises installed engines. Adding a new engine to the platform is a separate maintainer operation.

[Measured offline results](https://github.com/SufianTA/PowerAgentBench/tree/powergrid-conversion-generalization-v1.1.0/gridwork-acpf/research/generalization/arena_path) · [Downloadable release](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-conversion-generalization-v1.1.0)
