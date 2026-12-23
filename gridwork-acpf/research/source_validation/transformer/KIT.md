# Metered AC power-flow solver 1.0.0

Run a balanced, fixed-topology AC power flow from an unsolved MATPOWER v2 JSON object. The result includes the solved bus state, source-oriented terminal powers, native shunt meter readings and an independent decision on the original case.

## Run the included example

Extract the complete ZIP to a directory and open a terminal there. Use Python 3.12 in an activated virtual environment.

```sh
python -m pip install -r requirements.txt
python solve.py example.json --output result.json
```

The example has buses 7 and 23, a 33-to-132 kV branch, a 1.08 tap at bus 7, a +13° phase shift and +0.11 pu of branch charging. A successful run reports `accepted`, `flipped_rows: [1]` and two signed native shunt readings. Each terminal reading includes its own measured shunt contribution.

## Run your source

```sh
python solve.py case.json -o case-result.json
python solve.py case.json --source-start -o case-source-start.json
```

The default is a flat start. The second command uses VM and VA from source bus rows, aligned by bus ID. The basic profile uses Newton–Raphson, a pi transformer model, fixed taps, native tolerance 1e-9 MVA and at most 50 iterations. The independent review uses a 1e-6 tolerance and the basic local-PV contract. This profile holds PV voltage targets and leaves reactive-limit switching disabled.

Supply `version`, `baseMVA`, `bus`, `gen` and `branch`. Bus rows have 13 columns, generator rows have 10–21 columns, and branch rows have 13 columns. Generator bounds can encode positive and negative infinity as the strings `"+inf"` and `"-inf"` in their corresponding upper and lower limit columns. Standard ancillary fields `areas`, `gencost`, `bus_name`, `genfuel` and `gentype` are accepted. Additional fields such as `dcline` give an indeterminate result at the source stage. MATPOWER .m functions require an external native export before using this command.

## Read the output

| Field | Meaning |
| --- | --- |
| `input_sha256` | Digest of the exact input JSON file, including final whitespace |
| `native_converged` | Native solver status |
| `solution` | Bus IDs, VM in pu, VA in degrees, generation by bus, and original branch-end P/Q pairs in MW/MVAr |
| `mappings` | Zero-based source row and native element identity, including orientation and source bus IDs |
| `series_terminals` | Native series P/Q readings at the original from/to ends before adding charging |
| `native_shunts` | Meter index, one-based source branch row, side, bus, 1-pu rating, solved MW and MVAr |
| `missing_observations` | Paths and native values for nonfinite measurements preserved as JSON null |
| `audit` | Independent source review of scheduled injections, reported generation, terminal powers, slack voltage/angle and local PV regulation |

The command emits JSON on stdout unless an output file is specified. Exit code 0 means accepted, 2 means inconsistent and 3 means indeterminate. Inspect `audit.reason` or `audit.failing_checks` when the decision is not accepted. If source-terminal assembly fails, the normalized solution can be null while native series and shunt evidence remain available. The source reviewer receives the original, unmodified case. The distribution includes project source and the independent review implementation. Install the native numerical dependencies from the supplied pins.
