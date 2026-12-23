# RTS-73 after an independently checked AC redispatch

A native AC optimal power flow on the unchanged public network produced a feasible fixed-dispatch control. Native MATPOWER then solved the basic **and simultaneous Q-limit** power-flow profiles on both generator orderings. All 12 downstream engine/profile/order attempts were assessable, including both guarded reference-bus reconstructions. Changing the dispatch answers a different question from rerunning the original scheduled input. The [original fixed-schedule experiment](../parallel_reference/README.md) still has two missing native Q-limited references. This post-release study had its own [preregistered inputs, thresholds and stopping rule](https://github.com/SufianTA/PowerAgentBench/commit/2e34df86ae5902bcc1eb35c80961203104b0b53f).

## Witness on the original network

Native MATPOWER 8.1 MIPS AC OPF returned success and an objective value of **189,764.08209446** under the original cost curves. Total generation changed from 6,661.500 MW scheduled to **8,684.460885 MW** in the witness. The original active load remained 8,550 MW, and modeled branch losses were 134.460885 MW. Summed absolute unit PG changes were 3,192.158852 MW. This is a feasible point at the declared thresholds, without a global optimality claim.

A separate standard-library checker reconstructed each oriented branch's two currents using the original series admittance, shunt charging, tap and phase shift. It compared both terminal powers to the native state, included original bus shunts and loads in nodal balance, and checked the bounds of all 99 online generators and all 120 rated and angle-constrained branches. [Equations in code](witness.py) · [Two circuit controls and nine perturbed-field checks](test_witness.py)

| Independent check | Maximum error or excess | Registered bound |
|---|---:|---:|
| Nodal active balance | 5.02e-10 pu | 1e-6 pu |
| Nodal reactive balance | 2.69e-9 pu | 1e-6 pu |
| Original-branch terminal equations, either end | 2.84e-14 pu | 1e-6 pu |
| Bus voltage and generator P/Q bounds | 0 | 1e-6 pu |
| Branch apparent-power limits and angle bounds | 0 | 1e-6 pu / 1e-5 degrees |

The smallest apparent-power margin was 11.9375 MVA. The minimum voltage margin was just 3.33e-9 pu, and the minimum Q margin was 4.07e-5 Mvar. Feasibility at these tolerances does not establish a disturbance margin.

## Fixed-PF transformation

The first new MATPOWER .m file changes only bus VM/VA, online PG/QG, and each online VG set to its solved local bus magnitude. It retains the original network, demands, shunts, status, limits, original bus types and generation costs. The second reverses the four original bus-101 generator records and carries their corresponding cost rows. Both files are standalone literal matrices. Native Octave reloads each emitted file and compares all numerical matrices with the expected transformation before running a solver.

The 100 MVA base, original IEEE/PGLib attribution header and CC BY 4.0 license are retained. Each file adds a derivation note naming the source version, solver and changed fields. [PowerGrid_RTS73_Redispatch_Cases.zip](PowerGrid_RTS73_Redispatch_Cases.zip) · [Transformation](prepare.py) · [Source PGLib input](https://github.com/power-grid-lib/pglib-opf/blob/dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3/pglib_opf_case73_ieee_rts.m)

## What the three power-flow implementations reproduced

The table takes the worst value across the two source orders and both limit settings. The electrical comparison covers bus magnitude, slack-relative angle, oriented branch terminal P/Q, and online generation summed by original bus. Every implementation matched the OPF witness on those quantities within the prespecified tolerances.

| PF implementation | Max terminal gap vs OPF (pu) | Max unit Q gap vs OPF (Mvar) | Max unit Q gap vs native MATPOWER PF (Mvar) |
|---|---:|---:|---:|
| MATPOWER 8.1 | 9.36e-10 | 3.34212 | Reference |
| Direct pandapower converter | 2.84e-14 | 2.69e-7 | 3.34212 |
| Source-mapped equivalent with guarded reference | 2.84e-14 | 3.34212 | 1.88e-8 |

Across all 12 runs, maximum bus magnitude, relative angle, and bus-aggregate generation differences from OPF were 7.69e-12 pu, 1.40e-8 degrees and 2.99e-9 pu respectively. Reversing the bus-101 records preserved every engine's results within the thresholds. The limits-enabled guarded reference observed one control stage at **109.963758 Mvar** in each ordering, inside the original bus-113 aggregate interval of 0–240 Mvar. This control exercised the enabled profile without triggering a reference reassignment or an active limit transition. It supplies the previously missing kind of comparison under a **different fixed dispatch**.

Source unit 33 at bus 123 illustrates why the comparison target matters. AC OPF assigned 31.920083 Mvar, while native MATPOWER PF assigned 35.262206 Mvar under its per-bus reactive-range sharing convention. The direct converter kept the OPF dispatch numerically on this input. The source-mapped equivalent reconstructed the native PF convention. The underlying terminal flows and bus injections were consistent for both. Adopting an OPF state as the starting point does not make OPF machine allocations uniquely identifiable from the power-flow equations.

## Reproduce

Run `python verify.py` here to recompute the independent feasibility checks and every downstream comparison from [full numerical evidence](evidence.json.gz). Run `python -m unittest discover -s . -v` to check the signed tap, phase and shunt conventions and negative controls. [Machine-readable summary](endpoints.json) · [Native workflow](../../../../.github/workflows/gridwork-rts73-redispatch.yml) · [Original run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51453228187)

The workflow binds MATPOWER, PGLib and pandapower to immutable revisions and rechecks the earlier reference wrapper before use. Solver versions and full source and derived hashes are recorded in the evidence. The witness, fixed-PF controls and feasibility statement apply only to the stated balanced steady-state model. No hosted PowerArena run was performed for this addendum.

A second clean native job rebuilt a byte-identical case ZIP and reproduced every stored OPF and PF number for both orders and profiles. Run `python checks/verify_repeat.py` to check both full numerical payloads, their source revisions, and the archived ZIP digest. The only evidence fields that changed were the CI run ID and runner commit. [Independent run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51454253394) · [Repeat receipt](repeat.json) · [Repeat evidence](repeat-evidence.json.gz)
