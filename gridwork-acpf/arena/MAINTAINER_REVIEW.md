# Gridwork ACPF — PowerArena adapter review

**Candidate revision** [e0cf6186](https://github.com/SufianTA/PowerAgentBench/tree/e0cf618619be2bf8342b897f263205c7eb1405de/gridwork-acpf). **Solver core blob** `0eb6a2d61ac99f7104bd6bc02d4ac1fc81269c13`. The two candidate profiles use case initialization, a 50-Newton-step total budget and maximum specified-power mismatch of 1e−8 pu. Branch taps, phase shifts and shunts remain fixed. Basic holds PV voltage. Q-limited can clamp and release PV buses against aggregate online generator limits. The runner independently reconstructs terminal currents, bus injections and regulating-bus conditions.

## Result for the published suite

An external GitHub Actions runner solved each checksum-pinned MATPOWER 8.0 input and compared it with the published MATPOWER tables. It checked both active and reactive flow at both branch ends, bus voltage magnitude and wrapped angle, and generator totals by bus. All eight case/profile combinations had complete ID coverage and matched within the published numerical thresholds.

| Case | Basic | Q-limited |
|---|---|---|
| WSCC 9 | Matched | Matched |
| IEEE 14 | Matched | Matched |
| IEEE 118 | Matched | Matched |
| ACTIVSg2000 | Matched | Matched |

Across the suite the largest voltage-magnitude difference was 6.54e−11 pu, the largest wrapped angle difference was 1.17e−11 rad, and every compared power differed by less than 1.20e−9 pu on the system base. In ACTIVSg2000 the adapter accounted for all 2,000 buses, 3,206 branches and 544 generator rows, including 112 offline generators. The generator unit export uses a documented allocation convention. The scoring comparison aggregates at the generator bus.

[Eight bundles, source mappings, settings and raw differences](https://github.com/SufianTA/PowerAgentBench/actions/runs/51259090630/artifacts/17632166289) · [Replay logs](https://github.com/SufianTA/PowerAgentBench/actions/runs/51259090630) · [Independent 42-scenario study](../evidence/linux-ci-51258094554.json)

## Run and review

The [source and CLI](https://github.com/SufianTA/PowerAgentBench/tree/e0cf618619be2bf8342b897f263205c7eb1405de/gridwork-acpf) and [table adapter](https://github.com/SufianTA/PowerAgentBench/tree/e0cf618619be2bf8342b897f263205c7eb1405de/gridwork-acpf/arena) include a PowerIO 0.12.5 ingestion path and a standalone candidate exporter. A documented Linux image solves without network access. A separate held-back comparison step reads the published result tables. The public replay establishes numerical agreement with the platform's MATPOWER entry. An Arena-operated run is required for commercial-reference verification, comparable timing, and listing.

## Feedback from implementing the adapter

The original file digests and downloadable Parquet tables made a field-by-field comparison possible. A machine-readable mapping from each source row to its canonical component ID, status and effective bus type would shorten onboarding. ACTIVSg2000 needed 93 PV-to-PQ restatements, and the output included 112 offline generator rows. An official example that includes a parallel circuit and multiple generators at the same bus would exercise both mapping rules in a small fixture.

**Admission request.** Please run the pinned candidate under both profiles using the Arena harness, verify against the commercial references and collect timings on the shared runner. We can supply the versioned adapter, container and all eight result bundles. [PowerArena maintainer review](https://powerarena.dev/about/#adapter-review)
