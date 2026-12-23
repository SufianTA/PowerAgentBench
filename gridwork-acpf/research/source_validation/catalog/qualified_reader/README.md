# PowerArena source reviewer with terminal bus names, v1.1.0

Unpack the ZIP. Use Python 3.10 or newer to review a PowerArena result archive against the exact original MATPOWER file uploaded for that run.

```sh
python review-export.py results.zip original.m --output receipt.json
```

The command retains original source SHA-256 binding, archive checks, PowerIO 0.12.5 identities, both original branch terminals and basic/Q-limit physics checks. Exit codes are 0 for accepted, 2 for an inconsistent solver result, 3 for an indeterminate result and 1 for an output-path error. For mixed solver receipts, an indeterminate result takes precedence. The JSON field `source_reader_version` identifies this release as `powerarena-bus-name-reader/1.1.0`. The `reviewer_version` field identifies the physics engine.

Version 1.1.0 also accepts a terminal `mpc.bus_name` cell vector with exactly one single-quoted literal per original bus row. The opening brace and closing `};` each occupy their own assignment/delimiter line. Each label ends in a semicolon. The literal alphabet includes ASCII letters, digits, spaces, underscores, periods, commas, hyphens, plus signs, parentheses, slashes, number signs, colons and doubled apostrophes. A final function `end` and ordinary trailing comment lines are permitted. Computed labels, additional field assignments and mismatched row counts receive an indeterminate decision. Original bus identifiers still control the association with solver rows.

To import the reviewer, add the extracted `gridwork-acpf/research/source_validation/catalog` directory to `sys.path`, then use the following API.

```python
from qualified_reader import VERSION, measure, parse_source

physical_model = parse_source(original_file_bytes)
receipt = measure("results.zip", "original.m", tolerance=1e-6)
```

From a repository checkout, set `PYTHONPATH=gridwork-acpf/research/source_validation/catalog` and invoke `python -m qualified_reader results.zip original.m`. Within the portable ZIP, `base-reviewer-README.md` describes the underlying archive contract and existing synthetic example.
