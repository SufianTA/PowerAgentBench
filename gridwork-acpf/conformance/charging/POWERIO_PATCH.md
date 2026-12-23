# PowerIO v0.12.5 transformer terminal ownership patch

The released pandapower JSON writer can represent continuous electrical charging on a transformer by creating two shunt rows, one per terminal. Its element map gives the native transformer row for each source branch and omits the generated shunt rows. At a shared bus, a native shunt label or its MVAr value alone cannot establish which source circuit owns it.

The proposed patch records the native shunt row label when the exporter creates the row and retains the source branch and terminal in the sidecar. A branch that produces auxiliary rows gains an optional `terminal_charging` object. Each present `from` or `to` entry carries its target table, written row position and native key. The shunt writer receives the same label as the sidecar. A zero-admittance end emits no auxiliary row. Physical bus shunts retain their own native rows.

The regression fixture includes two charged transformers, both connected from source bus 1 (138 kV) to bus 2 (230 kV), plus a 2.5 MVAr physical bus shunt. The exporter writes the native transformer HV end at the source from bus, even with this ordering of voltage bases. The original branch orientation and its sidecar `flip` flag remain available to consumers.

| Source owner | Source end | Native shunt key | Nominal reactive consumption |
| --- | --- | ---: | ---: |
| Physical bus shunt | Bus 1 | 0 | −2.5 MVAr |
| tx-east | From | 1 | −6 MVAr |
| tx-east | To | 2 | −6 MVAr |
| tx-west | From | 3 | −4 MVAr |
| tx-west | To | 4 | −4 MVAr |

Use the sidecar's native keys to look up solved shunt MW/MVAr values and add them to the matching source terminal, following the native consumption convention. The physical shunt contributes to bus balance. It is excluded from the four branch-end assignments.

## Review and reproduce

The patch targets the exact [PowerIO v0.12.5 source](https://github.com/eigenergy/powerio/tree/deaec0de574e1418d7ea8095fd72654ad1b85e11). From a clean checkout at that revision:

```sh
git apply --check /path/to/powerio-v0.12.5-terminal-ownership.patch
git apply /path/to/powerio-v0.12.5-terminal-ownership.patch
cargo test --locked -p powerio-tx --lib writer_maps_parallel_transformer_charging_to_source_ends -- --nocapture
cargo test --locked -p powerio-core --lib element_map
```

The compiled exporter produced [parallel-transformer-map.json](parallel-transformer-map.json) during the [pinned-source CI run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51265862556). The patch is maintained here for upstream review.
