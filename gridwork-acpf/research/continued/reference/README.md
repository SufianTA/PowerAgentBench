# Native MATPOWER reference for shared voltage control

Sixteen native power-flow runs tested two co-located, available generators on one lossless two-bus circuit. They have the same voltage target, 1.04 pu, and unequal reactive capabilities of ±5 and ±40 MVAr. The study crosses four local reactive demands, two generator orders and two solver settings. MATPOWER 8.1 converged for all sixteen. Reversing the rows produced exactly zero change in every measured bus voltage, angle and terminal flow in both profiles. The largest change in generation after matching unit identity was 2.67e-15 MVAr.

[Preregistered design](https://github.com/SufianTA/PowerAgentBench/commit/2490694e58b74cb07754d4586ae04bb04d7fa242) · [Executed code](https://github.com/SufianTA/PowerAgentBench/commit/b52e36550b81b25347498a6a6b4d60d6fdfe3813) · [Native workflow](https://github.com/SufianTA/PowerAgentBench/actions/runs/51448343936)

## Native results

At unconstrained voltage every load has receiving-end line Q of 18.567543 MVAr, voltage magnitude 1.04 pu and angle 5.517734 degrees. Sending-end and receiving-end real power into the line are -40 and +40 MW. The table gives unit identity by its independently specified active dispatch, 15 MW at A and 25 MW at B.

| Q demand at bus 2 (MVAr) | Basic Q at A / B (MVAr) | With limits, Q at A / B (MVAr) | With limits, bus 2 | With limits, bus 2 voltage (pu) |
|---:|---:|---:|---|---:|
| 0 | 2.063060 / 16.504482 | 2.063060 / 16.504482 | PV | 1.040000000 |
| 30 | 5.396394 / 43.171149 | 5 / 40 | PQ at upper bound | 1.031640775 |
| -40 | -2.381384 / -19.051073 | -2.381384 / -19.051073 | PV | 1.040000000 |
| -80 | -6.825829 / -54.606629 | -5 / -40 | PQ at lower bound | 1.076929040 |

At +30 and -80 MVAr the constrained receiving-end line Q is +15 and +35 MVAr, respectively. Adding local demand recovers total generator Q of +45 and -45 MVAr. These signs follow the convention that terminal powers flow from a bus into the branch.

## Independent checks and scope

With bus 2 voltage written as a + jb and V1=1, the fixed MW injection determines b=0.1. At a PV solution a is the positive square root of (1.04² - b²). The total generator reactive output is Qd + 400(a²+b²-a). At a combined reactive bound, Qg is fixed and this quadratic determines the high-voltage root. These equations predict the bus voltage and both terminal powers. They do not specify how machines divide Q at the same node. Under the finite ranges here, MATPOWER's MP-Core rule assigns Q in proportion to available range after offsetting from the lower bounds. This yields fractions 1/9 and 8/9 for these symmetric ranges. Native mode records, row identity and limits are part of the evidence. [MATPOWER power-flow model](https://matpower.app/manual/matpower/ACPowerFlow.html) · [MP-Core power allocation](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/lib/%2Bmp/mm_shared_pfcpf_ac.m#L127-L188) · [Native reactive-limit handling](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/lib/%2Bmp/task_pf.m#L80-L130)

Across all sixteen records, the largest absolute closed-form error was 1.87e-12 pu in magnitude, 4.07e-11 degrees in angle and 8.37e-10 MW/MVAr over the ten unit/terminal power quantities. The fixed-40 MW transfer appears in all records, including the two constrained conditions with appreciably different voltages. Equal target voltages make each row permutation an electrically interpretable control. Contradictory setpoints and the choice of which active machine balances slack P are different questions. Prior upstream work already documents mapping additional active machines to fixed-Q devices in pandapower. Its direct-importer classification should not be attributed to the PowerIO route without running that path independently. [Upstream discussion](https://github.com/e2nIEE/pandapower/issues/2685)

## Reproduction

Run `python verify.py` in this directory to regenerate the original case byte digests and compare all measured source rows with the independent equations using standard-library Python. Each of the eight source .m files was generated once and reused for both native profiles. Generate them locally with `python inputs.py input-cases`. The [runner](native.m) and the [workflow](../../../../.github/workflows/gridwork-reactive-capability-reference.yml) specify the settings for Octave and the pinned MATPOWER checkout. The [receipt](native.json) records both source bus rows, all three generator rows, both oriented terminal powers, native status and software provenance.

The measured sample is one topology, four load points and two representational orders. This result establishes a native reference for this family. It neither certifies alternative generator-sharing policies nor estimates the frequency of differences in power grids.
