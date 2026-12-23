# PowerArena source reviewer with literal bus names, v1.1.0

Download [PowerArena_Source_Review_Bus_Names_v1.1.0.zip](PowerArena_Source_Review_Bus_Names_v1.1.0.zip). Its SHA-256 is `2b3e422e5f3f69495e2dd651b202480adcec747155f49dbf307da93f97cffddf`. Extract the archive and run the portable command below. [CLI and importable API](README.md)

```sh
python review-export.py results.zip original.m --output receipt.json
```

The base ZIP used for the build has SHA-256 `9f57ce5d3c4d1d3072c8c623ab481793280a72d82cebba807ab55dd4763157bc`. The build verifies that digest. The new archive has its own name, deterministic ZIP metadata, member hash inventory and version stamp in every receipt. It carries its own copy of the base reviewer. `qualified_reader.parse_source` supports the narrow literal label grammar, and `qualified_reader.measure` retains the underlying binding and scoring rules. Qualification tested both import orders with the original and qualified modules in one interpreter.

## End-to-end qualification

CI rebuilt the shipped ZIP byte for byte, checked every member, extracted it and exercised its actual `review-export.py` on 20 complete local ZIP/source pairs. Five original model files came from MATPOWER 8.1 at `1a828c7af590714499284e36ee9c81273388c594`. For these five, native MATPOWER in Octave supplied converged AC basic PF solutions. The test encoded the solved buses, generators and both ends of each branch into PowerArena-format tables with reversed row order, using the bridge's existing PowerIO identity mapping. Case files and their result archives stayed in scratch. This tests local archive-format interoperability. It generated zero hosted PowerArena exports.

| Complete archive/source trial | Qualified reviewer | Base reviewer comparison |
| --- | --- | --- |
| `case14`, `case_ieee30`, `case57`, `case118`, `case145`, unmodified source bytes | All 5 accepted | All 5 indeterminate |
| Original synthetic teaching case in basic and Q-limit profiles | Both accepted | Both accepted |
| Same teaching case with literal labels in both profiles | Both accepted | Both indeterminate |
| Sending-end Q changed on the second parallel branch | Inconsistent at `branch:2:from` | — |
| Computed label, wrong label count, appended DC line, executable reassignment | All 4 indeterminate | — |
| Unbound source, declared bus restatement, wrong branch UID | All 3 indeterminate | — |
| Stock `case33bw`, `case2736sp`, `case_ACTIVSg200` sources | All 3 indeterminate at the parser | All 3 indeterminate |

The receipt records all 20 source and archive hashes, expected comparison outcomes, physical witness location, refusal reasons, binding status and source-reader version. The three stock decline trials intentionally stop before count or physics checks. [Qualification receipt](qualification.json) · [Native qualification CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51428441428) · [All 78 stock sources](../README.md)

The release can be rebuilt and checked from the repository checkout with Python 3.10+, Octave on PATH and a clean local MATPOWER checkout at the pinned commit.

```sh
d=gridwork-acpf/research/source_validation/catalog/qualified_reader
python "$d/build_kit.py" /tmp/rebuilt-reviewer.zip
python "$d/qualify.py" /path/to/matpower qualification.json
```
