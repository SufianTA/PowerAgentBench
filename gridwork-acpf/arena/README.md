# PowerArena comparison and maintainer review

This guide records the demo-acpf publication generated on 2026-12-21 at 02:02 UTC. It identifies harness revision `745ce61` and converter PowerIO 0.12.5. The public cases are WSCC 9, IEEE 14, IEEE 118 and ACTIVSg2000. The runner and scoring rules can change. [Method](https://powerarena.dev/about/) · [Cases](https://powerarena.dev/cases/)

## Electrical contract

| Parameter | Basic | With reactive limits |
|---|---|---|
| Problem | `pf-basic-v1` | `pf-qlim-v1` |
| Analysis | AC power flow | AC power flow |
| Initial voltages | Case start | Case start |
| Solver target and maximum iterations | Infinity norm of bus mismatch ≤ 1e−8 pu, 50 iterations | Same |
| Voltage control | Fixed PV and slack voltage magnitudes | PV buses may release voltage to enforce aggregate online generator limits |
| System controls | Single slack, taps/shunts/phase-shifters fixed, area interchange disabled | Same |

The independent verifier recomputes real-power balance at PV and PQ buses, reactive-power balance at PQ buses, and voltage setpoints at regulated buses. Its provisional double-precision tolerance is 1e−6 pu. For a PV bus below its voltage target, reactive output must be at the sum of its online generators’ upper limits. Above target it must be at the lower limits. At target it must be inside those limits. Separate consistency checks flag reported branch flows and generator quantities that disagree with the voltages. [Verification method](https://powerarena.dev/about/)

The comparison requires every in-service element. It checks voltage magnitude, wrapped angle differences, active and reactive flow at both branch ends, and generator output summed by bus. The per-quantity threshold is 1e−4 pu for magnitudes and powers and 1e−4 radians for angles. Both PSS/E and PowerWorld must agree in a two-reference match. Local agreement with an open solver tests interoperability. The platform issues the commercial-reference verdict. [Comparison method](https://powerarena.dev/about/)

## Published result bundle

The WSCC 9-bus MATPOWER basic entry provides four downloadable files. The case page exposes these under **Result files, settings and who did not enter**. Preserve case element identities in all tables. The physical fields below are the Arena summary example; the three table links point to the actual Parquet schemas.

| File | Published content |
|---|---|
| [summary.json](https://powerarena.dev/files/case9.matpower.pf-basic-v1/summary.json) | `contract` (1), `run_id`, `analysis` (acpf), `method`, `termination`, `iterations`, `reported_mismatch_pu`, `reported_mismatch_norm`, `losses_mw`, `slack_p_mw`, `slack_q_mvar` |
| [bus.parquet](https://powerarena.dev/files/case9.matpower.pf-basic-v1/bus.parquet) | String `bus`, float64 `vm_pu` and `va_deg` |
| [gen.parquet](https://powerarena.dev/files/case9.matpower.pf-basic-v1/gen.parquet) | String `gen`, float64 `p_mw` and `q_mvar` |
| [branch.parquet](https://powerarena.dev/files/case9.matpower.pf-basic-v1/branch.parquet) | String `branch`, float64 `p_from_mw`, `q_from_mvar`, `p_to_mw`, `q_to_mvar` |

In this published MATPOWER run the solver reports four iterations, 4.64102147448 MW losses, and slack generation of 71.64102147448 MW and 27.04592353349 MVAr. Comparing against these aggregate values alone would miss individual voltage, angle and branch-flow errors. [Case and results](https://powerarena.dev/cases/case9/)

## Export a candidate

From `gridwork-acpf/`, run:

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3 pyarrow==19.0.1
python arena/bundle.py two_bus.json candidate-results --case-id demo --profile pf-basic-v1
```

The exporter accepts ordered MATPOWER v2 array JSON and builds the four v1-style result files. Its sidecar records source hashes, element identifiers, branch orientations, and generator output summed by bus. For colocated units it also reports the modeled split used to populate `gen.parquet`. The split follows the MATPOWER 8.0 bookkeeping convention and does not affect the electrical comparison, which uses the bus total. The exporter refuses incomplete or unverified solutions. [MATPOWER allocation](https://github.com/MATPOWER/matpower/blob/8.0/lib/pfsoln.m)

## Reproduce the published-table comparison

```sh
python arena/replay.py
```

The replay retrieves the four original MATPOWER 8.0 fixtures listed by PowerArena, checks the published SHA-256 for each and applies the published bus-type normalization rule. This source-level replay uses the solver's MATPOWER input path. PowerArena uses a PowerIO 0.12.5 conversion. Each run compares all bus voltages and wrapped angles, all branch powers, and summed generation against the downloadable MATPOWER outputs. It pins each downloaded result file by digest, records per-field maxima and element identity, and writes `arena-replay.json` and candidate Parquet bundles. The script exits unsuccessfully if a requested comparison fails. CI archives the files and independently exercises the reference-free export command.

[Replay workflow](https://github.com/SufianTA/PowerAgentBench/actions/workflows/gridwork-arena-replay.yml?query=branch%3Agridwork-acpf-solver-v1) · [Published sources](https://powerarena.dev/cases/) · [Normalization](https://powerarena.dev/about/#bus-types)

## Maintainer review and admission

The public runner accepts a **case** and a selection of installed solvers. Its December snapshot accepted MATPOWER, PSS/E, IIDM, UCTE, PSLF, PowerWorld, IEEE CDF and solver JSON files, up to 20 MB and 10,000 buses. Custom cases receive verifier checks. [Run a case](https://powerarena.dev/upload/)

The methodology requests the adapter revision, solver version and solver settings for **each problem** before awarding the maintainer-reviewed label. The published contact for this evidence is `contact@semagram.energy`. A release handoff should identify the commit, reproducible entry command, generator-limit policy, starting voltages, precision and tested cases. Ask the maintainers for their adapter invocation, identifier mapping and onboarding route. The published result examples establish output conventions but do not document an upload API for third-party solver code. A hosted verdict or listing requires action by the platform. [Maintainer review](https://powerarena.dev/about/#adapter-review)

## Feedback for the platform team

A downloadable reference adapter, a tiny canonical input, and the official verifier command would let new maintainers check schema, sign conventions and ID mapping before contacting the team. A published ACTIVSg2000 reactive-limit switching trace would also help maintainers distinguish input-conversion discrepancies from differing PV/PQ transitions. In the December snapshot three of seven solvers in this profile matched the commercial references. [ACTIVSg2000](https://powerarena.dev/cases/ACTIVSg2000/#pf-qlim-v1)
