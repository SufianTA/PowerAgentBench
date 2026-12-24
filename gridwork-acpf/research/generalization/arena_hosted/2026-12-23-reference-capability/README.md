# Collect and check the December 23 PowerArena study

**December 23 hosted results.** Five fresh guest uploads produced ten verified solver outputs. [Measured findings and scope](MEASUREMENTS.md) · [Sanitized numerical rows and archive digests](ledger.json) · [RTS-73 witness comparisons](rts73-measured.json)

This directory provides a private-ZIP reader for the registered reference-bus, reactive-limit and RTS-73 inputs. The [earlier PV measurements](../README.md) and [December 23 session check](../2026-12-23-session-check/README.md) have their own records. A successful software test here supplies no additional hosted solver observation.

## Use a downloaded result

Keep the downloaded ZIP files outside the public repository. Run from this directory with Python 3.10 or newer and replace the archive paths with the files PowerArena returned. The checker identifies the input by its SHA-256, independent of the local archive filename.

```sh
python check.py my-study.json --collect --archives /path/to/first.zip /path/to/second.zip
python check.py my-study.json
python check.py my-study.json --archives /path/to/first.zip /path/to/second.zip
python -m unittest discover -v
```

The first command requires a new output path. It carries over the original archive digest, uploaded input digest and byte count, selected profile, PowerIO and solver versions, solver status and numeric CSV rows. Raw guest links, job IDs, timing logs and free-text messages are excluded. The native solver verdict is recorded separately from the measured comparison. A missing engine or missing operating condition can leave a comparison unassessed. A service rejection with no ZIP must be recorded separately from these observations.

The reference-bus fixtures use the generator keys in the [source-bound PowerIO map](../../arena_path/arena-path.json). The offline and online identities move when the first two source rows swap. The Q-limit cases swap A and B at bus 2. The checker reports both direct wrapped angle differences and wrapped differences after subtracting the reference angle. All oriented branch terminals and identified machine rows participate. Unknown generator namespaces withhold source-unit attribution. Source-coordinate mismatches preserve the measured rows with an explicit reason. For the REF pair, the checker uses the original three branch impedances and charging, loads, voltage targets and source machine rows to independently reconstruct active/reactive balances. Two agreeing solvers can both fail these tests.

For q30 the [registered protocol](https://github.com/SufianTA/PowerAgentBench/blob/922ad05712764fd38b91693e32a56ffc3158501a/gridwork-acpf/research/continued/powerio/PROTOCOL.md) tests bus 2 against 1.0316407745153529 pu and compares oriented powers and each machine's reactive output. A supplies 5 MVAr and B supplies 40 MVAr in the offline MATPOWER reference. A hosted comparison must read both machine rows even if the sum is 45 MVAr.

The distinct scheduled active powers, 15 MW on A and 25 MW on B, provide a second check on the generator identifiers. A mismatch there leaves the individual Q verdict unresolved while retaining the raw table and aggregate comparison.

## Compare a redispatched RTS-73 receipt

```sh
python rts73.py my-study.json ../../../continued/redispatch_control/evidence.json.gz
```

This optional command requires the exact original-order redispatched case and the pinned numerical evidence file. It compares 73 voltages and relative angles, bus-level P/Q and oriented branch power with independently checked native states. For recorded Q at bus 123 it recomputes the admissible range at the **hosted bus total**. An ambiguous generator label leaves the individual row-33 reading unresolved. Running it on a ledger without the RTS-73 case returns an explicit missing result.

## Software qualification

The synthetic tests apply deliberate changes to known input tables. An 80 MW oriented-terminal error is detected after swapping endpoint P values, a 35 MVAr unit error is detected at an unchanged total, and a localized 0.25° phase change remains visible after removing a common 30° phase shift. A 360° wrap vanishes. Tests also cover the exact REF row permutation, common erroneous source exports, absent and unverified solvers, unknown identities, mismatched source hashes, and a complete one-engine ZIP that contains private placeholder strings. The placeholder strings do not appear in the sanitized record. As a compatibility check the extractor's numerical CSV fields were compared locally with all four previously archived PV solver outputs. These tests use synthetic mutations or prior measurements.
