# Reassemble source-circuit terminal flows

When a converter represents an original branch with a native series element and separate terminal charging shunts, its native branch row contains only part of the original terminal power. `source_terminal_flows` adds each explicitly owned shunt's solved P and Q to the correct end of the original circuit. Native branch and shunt rows are retained for inspection. Physical bus shunts stay separate.

The mapper needs the **solved** MW/MVAr at the operating voltage, with positive values entering the element from its bus. Both native branch ends must already be in source orientation. Normalize all bus IDs into one namespace using the converter's ID map. Distinguish parallel source circuits with unique IDs, and qualify native shunt IDs with their table if needed.

## Input and output

| Input list | Required fields |
|---|---|
| `branches` | `circuit_id`, `from_bus`, `to_bus`, `p_from_mw`, `q_from_mvar`, `p_to_mw`, `q_to_mvar` |
| `shunts` | `shunt_id`, `bus`, `p_mw`, `q_mvar`, and `kind` equal to `physical` or `conversion_generated` |
| `ownership` | `shunt_id`, `circuit_id`, `end` equal to `from` or `to`, and a nonempty `provenance` string identifying the ownership source |

Supply the native shunt inventory before filtering. Every declared conversion-generated shunt must appear once in ownership. A caller must have a conversion sidecar or equivalent evidence for each owner. Multiple parallel circuits can connect exactly the same pair of buses, so matching a bus is only a consistency check. A same-endpoint mislabel can still pass that check. The numerical source-case oracle detects such a mislabel in the included parallel-circuit test.

`source_branches` holds the reconstructed source rows. `native` holds the original input rows, `attributions` records every applied signed contribution and its provenance, and `retained_physical_shunts` lists the remaining devices. This operation conserves each bus's total signed power from branch terminals and shunts. Use the reconstructed branches plus remaining physical shunts for accounting. Counting the generated shunts again would duplicate their contributions.

Run from this directory with Python's standard library.

```sh
python source_terminal_flows.py converted-results.json > source-results.json
python -m unittest discover -v
```

A converter that emits explicit source-terminal entries may supply its complete map under `powerio_id_map` in place of `ownership`. Each `branch[circuit_id].terminal_charging[end]` entry carries `table`, `key` and `index`. A `shunt` table row with label `k` must use `shunt_id = "shunt:k"` in the solved inventory. The native positional index is cross-checked when that inventory also supplies `native_index`. Old maps without these charging entries fail on declared, unassigned generated shunts. Call `ownership_from_powerio_id_map(id_map)` to use the same translation from Python.

The CLI also accepts JSON on stdin. In Python, call `source_terminal_flows(branches, shunts, ownership)`. Malformed ownership, duplicate identities, missing endpoint evidence and nonfinite input powers raise `ValueError`. The CLI returns exit code 2 before emitting rows in those cases.

## Measured conversion example

The pinned experiment converted a two-bus network with parallel circuits using PowerIO 0.12.5 and ran pandapower 3.3.2. For source taps `[0,1]`, converter shunts `shunt:0` and `shunt:1` belong to source circuit `1-2-2` at the from and to ends. They carry **−6.3654 and −5.8806 MVAr**. Adding those values changes the native transformer terminal Q readings from +20.912396 and −13.865749 to +14.546996 and −19.746349 MVAr. The parallel line is untouched. The regression also tests reversed line/transformer roles and an all-line control. [Conversion receipt](../forensics/powerio-pandapower.json) · [Reviewed fixture mappings](receipt-ownership.json) · [Independent analytical oracle](../forensics/unity-tap-expected.json)

The illustrative mapping is specific to those three fixture inputs, each with at most one native transformer. A general converter should emit the source-circuit/end-to-shunt relationship when it creates each shunt. This utility handles terminal powers only. It neither estimates missing shunts nor translates voltage angle references.

## Compiled exporter and consumer together

The patched PowerIO writer emitted four explicit ownership records for two transformers connected to the same pair of buses. Native shunt 0 is a physical bus shunt. The two source transformers own shunts 1/2 and 3/4 respectively. The Python consumer read the emitted map and reconstructed both ends at prescribed 1.03∠30° and 0.99∠24° bus voltages. The independent original-circuit π calculation found a maximum component error of **2.84e−14 MW/MVAr**, down from **6.3654** with the raw native branches. Deliberately swapping the owners on the shared buses increased the error to **2.1218**. This test evaluates known phasors analytically. The separate native pandapower runs above check solved operating points. [Actual emitted map](parallel-transformer-map.json) · [Verification script](verify_parallel_export.py) · [Passed CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51266204082) · [Combined JSON receipt](https://github.com/SufianTA/PowerAgentBench/actions/runs/51266204082/artifacts/17634017849)

Run `python verify_parallel_export.py > parallel-projection.json` alongside the utility to regenerate the receipt, including the emitted map, signed native and corrected powers, attribution records, retained physical shunt and negative control.
