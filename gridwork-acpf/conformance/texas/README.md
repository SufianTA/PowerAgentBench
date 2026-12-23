# Why the Texas Q-limit solutions diverge

On the public, synthetic 2,000-bus Texas case, changing one decision in the same AC solver reproduces the two published solution families. Permanently fixing a regulator's reactive power when it first hits a limit reproduces the HELMpy, pandapower and Surge voltages. Allowing the regulator to resume voltage control when its bound points the wrong way reproduces the published MATPOWER voltages. The Sienna voltages are close to the first family, with a separately measurable residual. These observations concern ten specific published output bundles and the behavior of a controlled reproduction. The adapters' internal decisions remain unknown. [PowerArena case](https://powerarena.dev/cases/ACTIVSg2000/) · [Numerical evidence and input fingerprints](evidence.json)

## The discrepancy

For MATPOWER versus HELMpy under `pf-qlim-v1`, 1,537 voltage magnitudes and 1,979 voltage angles cross the comparison thresholds. Their union contains 1,995 of 2,000 buses. Across the two ends of each branch, 2,855 from-ends and 2,877 to-ends differ in P or Q. The largest absolute differences are 0.03076044 pu in voltage magnitude, 0.01465977 radians in angle, and 1.22298628 pu in a terminal power component on a 100 MVA base. We compute terminal quantities from published phasors on the checked source model. Separate tests compare those values with reported branch rows. [Published MATPOWER](https://powerarena.dev/files/ACTIVSg2000.matpower.pf-qlim-v1/summary.json) · [Published HELMpy](https://powerarena.dev/files/ACTIVSg2000.helmpy.pf-qlim-v1/summary.json)

At generator bus 1070, the sole online unit is at its **upper** limit of +34.19 MVAr while the voltage is 1.07076044 pu, above its 1.04 pu target. The profile permits an above-target voltage when reactive generation has reached the **lower** limit, here −23.11 MVAr. Releasing this upper limit allows the unit to reduce voltage. At bus 6257, the signal is smaller and has the opposite sign. Its unit stays at −21.53 MVAr with voltage 1.01990285 pu below a 1.02 pu target. This is visible at the 1e−6 verifier tolerance and disappears at a 1e−4 screening tolerance. [PowerArena methodology](https://powerarena.dev/about/) · [Bus witnesses](evidence.json)

## Same equations, switched policy

The input is MATPOWER 8.0 `case_ACTIVSg2000.m`, normalized at 93 PQ/PV buses according to PowerArena's rules. Both variants use the same sparse Newton equations, bus-aggregated online Q bounds, voltage setpoints, slack bus, initialization, numerical tolerance and simultaneous switching order. Both start with unconstrained AC equations. Each outer iteration fixes violating PV buses at Qmin or Qmax. In one variant, a formerly fixed, nonzero-range regulator may resume control after its voltage crosses the target in the opposite direction. Each new subproblem starts from the previous voltages and applies active regulator setpoints. [Pinned source case](https://raw.githubusercontent.com/MATPOWER/matpower/8.0/data/case_ACTIVSg2000.m) · [Experiment](control_study.py)

| Experiment | Regulator changes per round, clamped / released | Agreement |
|---|---|---|
| Freeze only, from the input case | 182/0, 12/0, 1/0 | HELMpy, max terminal difference 1.42e−9 pu |
| Permit release, from the same input | 182/0, 12/32, 5/4, 1/0 | MATPOWER, max terminal difference 1.88e−12 pu |
| Start with the full frozen voltage state **and** its 195 frozen controls, then permit release | 0/32, 4/4, 1/0 | MATPOWER, max terminal difference 6.92e−13 pu |

The third experiment changes a converged solution without changing any load or generator rating. A separate check feeds each of the five published voltage states into the reversible solver, restoring the input PV types and setpoints at initialization. All five arrive within 2.0e−12 pu of the published MATPOWER terminal powers. As a negative control, all five `pf-basic-v1` voltage solutions agree at every bus within 1e−4 pu and 1e−4 radians with reactive limits disabled. Sienna's basic solution still has six reconstructed terminals outside 1e−4 pu. [Full comparisons](evidence.json)

## Where each published output lands

The failure count tests each of the 391 original normalized PV buses. It checks aggregate Q bounds and compares voltage direction with the applicable bound. Aggregate Q uses only online units. The 1e−6 column uses a 1e−6 pu tolerance for both voltage and Q on the 100 MVA base. The 1e−4 column repeats the same test at a looser tolerance. Terminal comparisons in the last column use powers reconstructed from published voltages.

| Published output, Q limits enabled | PV failures at 1e−6 | PV failures at 1e−4 | Max terminal difference from freeze-only, pu |
|---|---:|---:|---:|
| MATPOWER | 0 | 0 | 1.2229863 |
| HELMpy | 32 | 31 | 1.42e−9 |
| pandapower | 32 | 31 | 3.94e−10 |
| Sienna | 52 | 31 | 2.14e−4 |
| Surge | 32 | 31 | 3.94e−10 |

All four alternatives flag the same 31 buses at 1e−4. Twenty-five have excess voltage with insufficient absorption, and six have low voltage with insufficient injection. All 31 are single-online-unit buses. The four solutions also hold slack bus 7098 at 1.0 pu, with Q near +191.79 MVAr inside its [−111.05, +498.38] range. MATPOWER holds it at the same voltage with +192.87 MVAr. The controlled experiment reproduces the main split while keeping the slack policy and generator aggregation fixed. The data contain no online generator group with conflicting voltage setpoints.

There are separate effects. The pandapower bundle's published branch powers differ from powers reconstructed from its own voltage by up to 8.29e−4 pu. The Sienna bundle has a maximum 3.51e−4 pu disagreement between reconstructed and reported bus generation, and 20 reconstructed terminals differ from freeze-only by more than 1e−4 pu. These residuals prevent a claim of exact branch agreement for those reported quantities. This study uses a single synthetic case, public solver outputs, and the published control rule. It does not establish internal adapter code paths, runtime rankings or an official arena verdict. [Recorded residuals and switching masks](evidence.json)

## Reproduce

From `gridwork-acpf/`, run with Python 3.12 and network access to the published bundles and source case.

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3 pyarrow==19.0.1
python conformance/texas/control_study.py --out texas-controls.json
python conformance/texas/check_evidence.py texas-controls.json
```

The full report records the source checksum, all 40 published file hashes, per-bus control diagnostics, pairwise comparisons and both directions of the switching experiment. The checker stops if the upstream snapshot changes before comparing numerical claims. The retained evidence contains the observed hashes, per-engine residuals and bus IDs so the measurements remain inspectable after the CI artifact expires. [Measurement run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51263653381) · [Complete report artifact](https://github.com/SufianTA/PowerAgentBench/actions/runs/51263653381/artifacts/17632244127) · [Automated reproduction](https://github.com/SufianTA/PowerAgentBench/actions/workflows/gridwork-texas-controls.yml?query=branch%3Agridwork-acpf-solver-v1)
