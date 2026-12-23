# Independent admission check for local AC voltage regulation

A converged Newton solve can satisfy the network equations while leaving a voltage regulator on the wrong reactive limit. This Python tool checks one candidate state against the original case. It reconstructs terminal currents and bus injections with the repository's [scalar network evaluator](../audit.py), then evaluates every local PV bus against its specified voltage and the aggregate reactive capability of its online generators. It accepts results produced by any solver that implements the documented input contract.

## Run a local candidate

From `gridwork-acpf/`:

```sh
python run.py two_bus.json --profile qlim > candidate.json
python regulation_audit/check.py two_bus.json candidate.json
```

The checker itself needs only Python's standard library. The first command invokes the example Gridwork solver and requires NumPy and SciPy. A case with zero PV buses has zero regulator checks. To see a nontrivial public comparison, use the replay below. To check an external solver, supply a raw solution JSON object and explicitly select `--profile qlim` or `--profile basic`. The checker returns JSON on standard output and exits with one of the following codes.

| Exit | Decision | Meaning |
| ---: | --- | --- |
| 0 | accepted | The supplied state passes the supported local control, fixed slack, source-network and reported-output checks at the stated tolerance. |
| 2 | inconsistent | The evidence identifies at least one failed check. `witnesses` identifies the failing PV buses. `failing_checks` and `max_residuals` distinguish electrical balance, generation, branch reporting and slack issues. |
| 3 | indeterminate | The case, result, policy or identities are absent, incompatible or outside the supported contract. The reason is included. |

## Verify a candidate through PowerGrid

The persistent service and Docker image expose [POST /api/regulation-audit](../system/API.md#verify-one-solver-result). The endpoint returns a bounded witness list, an explicit decision and a digest of the submitted request. [HTTP and container integration tests](https://github.com/SufianTA/PowerAgentBench/actions/runs/51270663765)

In a post-study replay, the server received all 27 eligible frozen states out of the 64 planned held-out operating points in the [regulator transfer study](../research/regulator_transfer/REPRODUCE.md). Each transformed case digest matched the locked record. Among these 27 states, the endpoint accepted 22 and flagged five. Four of the five had a material paired voltage difference above 1e−4 pu. For the fifth, IEEE RTS-24 at nominal load and half-width Q bounds, bus 18 missed its control graph by 8.33745e−5 pu. This is a control failure at the audit tolerance of 1e−6, below the paired study's voltage materiality threshold. All 27 service decisions agreed with the original study check. The 37 ineligible rows have no paired materiality label. The replay measures reproducibility of the delivered API. It reuses the study's case inputs and scalar network evaluator.

The [per-state HTTP receipts](service-holdout.json) contain input and result hashes, ranked witnesses, and the paired materiality labels. [Executed replay](https://github.com/SufianTA/PowerAgentBench/actions/runs/51271159474)

## Candidate contract

The case uses MATPOWER v2 matrix columns. Supply the original regulated bus types, setpoints and online reactive limits, before solver PV/PQ switching. Each energized component must have exactly one fixed slack. The slack holds the specified angle and voltage magnitude with unrestricted balancing P and Q for this profile. PV buses with no online generator, incompatible online setpoints, unsupported ideal branches and nonfinite physical inputs yield an indeterminate result. Fixed-Q generators at PQ buses use their scheduled injections.

### DC lines and the scope of an accepted state

Adapters must preserve the original MATPOWER `dcline` matrix when one exists. The checker uses its third column to identify in-service converters. It returns `indeterminate` for an active DC line because the AC output contract cannot account for its terminal injections. It can assess an ordinary AC candidate when the matrix is empty or all DC lines are out of service. An invalid row or ambiguous status yields an indeterminate decision. An adapter that drops active source equipment before submission has destroyed evidence the checker needs.

An accepted state meets the stated residual and control tolerances. Several distinct AC solutions can each pass. Close to a voltage-collapse point, even a small mismatch can correspond to a large voltage error, and a tolerance-level residual can occur when there is no exact solution. The [paired adapter revision trial](../research/adapter_revision_trial/) includes reproducible examples.

### Unbounded reactive capability in JSON

For MATPOWER generator Qmax (column 4, one-based), use the exact JSON string `"+inf"` to represent an absent upper bound. For generator Qmin (column 5), use `"-inf"` for an absent lower bound. Finite bounds are numbers in MVAr. Each marker is valid only in its specified field and sign. JSON `null`, numeric NaN or Infinity, opposite signs, and other string spellings are indeterminate. Publish a marker only when the original source explicitly states that capability is unbounded. The result reports each unbounded bus aggregate with the same string. All distance and residual fields are finite numbers.

Online bounds aggregate by bus. If one unit has unbounded upper capability, the aggregate upper capability is unbounded. A missing finite upper limit removes the Qmax mode, and a missing finite lower limit removes the Qmin mode. A doubly unbounded regulator must therefore hold its voltage target. The CLI and HTTP audit support this representation. A native MATPOWER basic solve on PEGASE-1354 supplied two unlimited lower and two unlimited upper Q limits. The HTTP service accepted all 259 PV bus targets, with maximum scheduled-injection residual 3.69e−12 pu and terminal reporting residual 1.44e−12 pu. This product check used the basic profile. The study runner and the locked controlled-policy experiment retain their separate input conventions and eligibility. [Measured receipt](native-basic-receipt.json) · [Native solver and HTTP verification](https://github.com/SufianTA/PowerAgentBench/actions/runs/51272034379)

A result has `converged: true`, `bus_ids`, `vm_pu`, `va_deg`, `generation_by_bus_mva`, `branch_from_mva` and `branch_to_mva`. Bus arrays follow the provided IDs, whose order may differ from the input. Branch arrays follow the **original case rows and orientation**, including zero rows for offline branches. Each power entry is an ordered [MW, MVAr] pair. Positive generation injects power into the bus. Positive branch power enters the named circuit at that terminal. Report the sum of online units at each bus and zero for a bus without online generation. Retain out-of-service bus IDs, using null voltage magnitude and angle together for omitted voltages. The checker attributes no individual-unit dispatch when several units share a bus.

The companion PowerArena replay verifies complete generator, branch and bus identities in the published tables before aligning them. It tests for nonzero offline unit outputs. The JSON CLI checks an input checksum when the envelope declares one, otherwise it marks source pairing as supplied by the caller. A hash identifies bytes. Signatures and source authenticity are separate concerns.

## What the number means

For a PV bus, define `dv = V − Vset`, `q = Q / baseMVA`, and bounds `l, h` on that same base. The allowed control graph has three pieces:

* Hold the voltage target while reactive generation is within [l, h].
* Above the target, generation must be at the lower bound.
* Below the target, generation must be at the upper bound.

The returned `control_distance_linf_pu` is the exact minimum common tolerance in the two coordinates (per-unit voltage, per-unit reactive injection) that admits the point. The three candidate distances are:

```text
target: max(abs(dv), max(l-q, q-h, 0))
Qmin:   max(max(-dv, 0), abs(q-l))
Qmax:   max(max( dv, 0), abs(q-h))
```

Take their minimum. This ranks a tiny voltage miss near a limit by the smallest change that could make the state consistent. Each witness retains the original voltage error, the required bound and the raw Q gap. Each coordinate has its own physical unit and base. This normalized distance expresses tolerance sensitivity and does not estimate economic cost or the operating-point shift after a control change. In the basic profile, the graph consists solely of the fixed-voltage target with unrestricted Q. A zero-range regulator in the reactive-limit profile may sit at its fixed reactive output on either side of its setpoint.

The default tolerance is 1e−6 in voltage per unit, powers per unit on the system base, and radians for the fixed slack-angle check. A constant angle shift can therefore trigger the named slack-angle check even when relative physics agree. Fixed tap, shunt and phase-shift values use the source case. Remote regulation, voltage droop, discrete deadbands or slack-limit switching require a different declared policy. Each check concerns a steady-state operating point. Stability, uniqueness, thermal security and contingency clearance require separate evidence.

## Reproduce the reference-free decision on public outputs

From `gridwork-acpf/`:

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3 pyarrow==19.0.1
python regulation_audit/replay_public.py ACTIVSg2000 matpower --profile qlim --out matpower.json
python regulation_audit/replay_public.py ACTIVSg2000 helmpy --profile qlim --out helmpy.json
```

The second replayed solver returns exit 2. To test both expected outcomes and verify all eight published result-file hashes and the source digest, run `python regulation_audit/verify_public.py`.

| Texas published solution | PV buses | Violations at 1e−6 | At 1e−4 | At 1e−3 | At 0.01 | Largest graph distance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| MATPOWER | 391 | 0 | 0 | 0 | 0 | 3.71e−13 |
| HELMpy | 391 | 32 | 31 | 27 | 11 | 0.03076044 |

The HELMpy bundle's scheduled-injection residual was below 8.8e−10 pu, and its reported terminal powers agreed with its own voltages within 4.1e−13 pu. Its largest local control inconsistency was at bus 1070. Each solution is checked independently. PowerArena had already documented the underlying control issue on this case. The example demonstrates a portable decision and its tolerance sensitivity. These known outputs are development examples and are excluded from any claim of held-out predictive validation.

[Recorded numerical evidence](evidence.json) · [Executed regression and published-data replay](https://github.com/SufianTA/PowerAgentBench/actions/runs/51270172688) · [PowerArena's MATPOWER adapter notes](https://powerarena.dev/solvers/matpower/)
