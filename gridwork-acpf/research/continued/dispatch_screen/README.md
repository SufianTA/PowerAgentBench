# Fixed-dispatch active-power coverage before solving

**Question.** Can the unchanged scheduled active injections plus the available reference generation cover signed active demand, even if every branch and shunt consumes zero MW? The screen returns `certified_shortage` only when the answer is mathematically no under its declared passive-network assumptions. Otherwise it returns `inconclusive`, or `unassessed` for an unsupported source. It calculates from the original literal MATPOWER v2 input without running the text or solving a power flow.

## Run one case

Use Python 3.10+ and a local MATPOWER v2 literal case. Within this repository the command is:

```sh
python gridwork-acpf/research/continued/dispatch_screen/screen.py /path/to/pglib_opf_case73_ieee_rts.m
```

For a clean directory with `curl` and Python, these three commands fetch the exact program and input tested here:

```sh
curl -fsSLo screen.py https://raw.githubusercontent.com/SufianTA/PowerAgentBench/43e444cd75d8b0927c5fdada6f43982884757a65/gridwork-acpf/research/continued/dispatch_screen/screen.py
curl -fsSLo pglib_opf_case73_ieee_rts.m https://raw.githubusercontent.com/power-grid-lib/pglib-opf/dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3/pglib_opf_case73_ieee_rts.m
python screen.py pglib_opf_case73_ieee_rts.m
```

To obtain the whole benchmark corpus in a checkout instead:

```sh
git clone --depth 1 --branch v23.07 https://github.com/power-grid-lib/pglib-opf.git pglib
git -C pglib rev-parse HEAD
python gridwork-acpf/research/continued/dispatch_screen/screen.py pglib/pglib_opf_case73_ieee_rts.m
```

Verify the PGLib revision is `dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3`. The case SHA-256 is `fe8f15a2391e2c92138b712d146b04c038f0727e8e9220e1c6065507ea12a22c`. The single-file [screen.py](screen.py) uses only the standard library and also runs when copied outside the repository. The SHA in its JSON describes the actual input file it read. [Upstream case source](https://github.com/power-grid-lib/pglib-opf/blob/dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3/pglib_opf_case73_ieee_rts.m)

## What is impossible in the source schedule?

The 73-bus file declares **8,550 MW** of real demand and **6,262.5 MW** scheduled across online non-reference machines. Its sole reference bus is 113, where all three available units have scheduled PG of 133 MW and PMAX of 197 MW.

| Policy | Fixed non-reference PG | Fixed co-located reference PG | Maximum flexible reference PG | Most total generation | Demand minus upper bound |
|---|---:|---:|---:|---:|---:|
| All three active reference units can redispatch within their P limits | 6,262.5 | 0 | 591 | 6,853.5 | **1,696.5 MW** |
| Only the first available reference unit balances P | 6,262.5 | 266 | 197 | 6,725.5 | **1,824.5 MW** |

These are lower bounds on the shortfall because real electrical losses can only increase the required supply. The earlier native MATPOWER basic solution assigned **2,333.427737 MW** to the first reference unit; the other two stayed at 133 MW. Summing source-oriented real branch terminal powers and bus real shunts independently recovers **311.927737 MW** of system losses. The first unit thus exceeded its source PMAX by **2,136.427737 MW**, exactly the zero-loss bound of 1,824.5 MW plus actual losses to rounding. The three reference units combined exceeded their total PMAX by **2,008.427737 MW**. [Native reference solution used](../natural_pv/README.md)

This finding is about a fixed schedule with real generator limits. The ordinary slack power flow treats slack P as unknown; a converged solution can violate PMAX. Adding enforcement of reactive limits to that solver does not add active-power constraints. An AC optimal power flow is free to change non-reference PG and thereby changes the premise. This calculation does not identify the reason for MATPOWER's reactive-limit error and does not declare the underlying RTS network or its OPF data infeasible. [MATPOWER AC power flow](https://matpower.app/manual/matpower/ACPowerFlow.html)

## Why the certificate holds

Let D be the sum of signed bus PD in MW, F the sum of scheduled PG at available non-reference units, H the scheduled PG of any held reference units, and C the sum of the flexible reference units' PMAX. Every admissible active dispatch has total generation at most U = F + H + C. An offline machine contributes zero. Negative PD is retained as a signed injection credit; summing only positive loads would change the inequality.

For a MATPOWER branch with complex tap t, series impedance r + jx and purely reactive charging, the sum of real powers injected into its two terminals is baseMVA × r/(r²+x²) × |Vfrom/t − Vto|². A finite phase shift changes the relative internal phasor but leaves this quantity nonnegative for r ≥ 0. A stored zero tap magnitude means unity. A MATPOWER bus with nonnegative GS consumes GS × |V|² MW. Hence every state under the model has total PG = D + losses ≥ D. If D > U, the schedule lacks at least D − U MW, regardless of a nonlinear solver, initial voltage or reactive allocations. [MATPOWER branch model](https://matpower.app/manual/matpower/Branches.html) · [Native branch-loss calculation](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/lib/get_losses.m)

A nonpositive D − U cannot establish feasibility because losses, reactive requirements, saturation, voltage conditions and other bounds can still prevent a solution. The screen does not assert that held units meet all of their own operating bounds or that excess power can be absorbed. The exact-decimal input check admits one connected energized network and one declared active reference location. Negative bus shunt conductance, negative resistance in an active branch, zero series impedance, multi-island inputs, embedded computation and unmodeled device extensions produce explicit abstentions. Disconnected out-of-service branches contribute nothing, and offline machines cannot supply capacity. No nominal kV fields are invented.

## Frozen 66-source result

The study used all 66 original names and Git blob IDs from the existing PGLib roster. Forty input files passed the stated profile. On 24, fixed generation plus even the combined reference-unit capacity fell short of signed active demand. On 16, the energy inequality gave no conclusion. The other 26 were outside the input profile. The first-reference-only convention changed the numerical upper bound in 15 of the 40 assessable cases, with no change to which files certified a shortage here.

| Disposition of each source | Count | Interpretation |
|---|---:|---|
| Certified shortage under both policies | 24 | Published fixed non-reference PG and the tested reference PMAX policy cannot meet signed demand even with zero losses. |
| Inconclusive under both policies | 16 | The necessary bound did not exclude balance. |
| Active branch fails the passive model check | 13 | Native source evaluation identified at least one negative-resistance active branch in every file in this group. |
| Declared reference lacks an available unit | 9 | The bounded reference policy is undefined under the source's bus declaration and statuses. |
| Bus type outside the connected energized PQ/PV/REF scope | 2 | Requires separate handling of isolated source buses. |
| Negative bus shunt conductance | 2 | The shunt can inject active power, violating the proof's modeled sign condition. |
| **Total** | **66** | Counted once by first disposition. More than one source assumption may fail in a file. |

Across the 24 certificates the all-reference lower bound ranges from 135 MW on case5_pjm to 42,231.655 MW on case19402_goc. These numbers characterize the supplied PGLib optimization inputs **when their initial non-reference dispatch is held fixed**. They are not estimates of shortage prevalence on electric grids, and they do not evaluate whether redispatch makes the OPF feasible. Reactive capability, terminal-flow agreement and active-dispatch coverage are separate tests.

## Reproduction and checks

The [exact-decimal source ledger](dispatch.json.xz) contains the original SHA-256 and Git blob, reference unit rows, PG/PMIN/PMAX and every assessed policy sum. The [native input readings](native-source.json.xz) were produced by Octave evaluating the 66 pinned published functions. The literal checker accepts a restricted MATPOWER grammar; it never executes source input. Decimal inexact arithmetic raises an exception and abstains. The native cross-check separately verifies eligibility and the signed demand, fixed and flexible generation contributions and the resulting gaps. All 40 assessable sources agreed within the declared native comparison tolerance, and the other 26 fell outside the native numeric profile.

Run these from the repository root for the saved receipts and input-only regressions:

```sh
python gridwork-acpf/research/continued/dispatch_screen/verify.py
python -m unittest discover -s gridwork-acpf/research/continued/dispatch_screen -v
```

Tests cover positive and exactly neutral gaps, a tiny positive decimal gap, negative real demand, offline units and branches, first-online selection, active phase shifts, admissible lossless reactance, inadmissible negative conductance, malformed inputs and model extensions. The [native workflow](../../../../.github/workflows/gridwork-dispatch-coverage.yml) recomputes the full census from source, checks the one-case CLI output and uses the earlier real terminal and generator results to reconcile observed system losses. [Registered protocol](https://github.com/SufianTA/PowerAgentBench/commit/36a4afce0017829d7d6b1a9a4bd402c507c4a033) · [Native computation](https://github.com/SufianTA/PowerAgentBench/actions/runs/51452971836) · [Fixed source roster](../census/roster.json)
