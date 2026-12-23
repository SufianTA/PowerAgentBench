# Offline PowerArena custom-export reviewer

Supply the result ZIP downloaded from a PowerArena custom case and the exact original MATPOWER v2 `.m` file uploaded for that case. One invocation reads all listed solvers. JSON records the archived platform verdict beside an independent original-source AC check for each solver. It needs Python 3.10 or newer and the standard library.

## Run the portable distribution

Unpack [PowerArena_Source_Review.zip](PowerArena_Source_Review.zip). Run from its top-level folder:

```sh
python review-export.py path/to/results.zip path/to/original.m --output receipt.json
```

To try an original synthetic two-bus case, the kit can generate a new example directory and review it offline:

```sh
python make-example.py demo
python review-export.py demo/results.zip demo/teaching.m
```

In a source checkout, the equivalent entry point is `gridwork-acpf/research/diagnostic_extension/arena_bridge/bridge.py`. Omit `--output` to print the JSON to stdout. With `--output`, supply a new filename in an existing, writable directory. If the path already exists, the CLI preserves its contents and asks for a new filename on stderr. An output-path error returns exit code 1.

Exit code 0 means every listed case passed the source checks, 2 means at least one was inconsistent, and 3 means at least one solver or the archive could not be graded. A mixed archive retains every available verdict. Numerical tolerance defaults to 1e-6 in per-unit/angle-normalized checks.

The source checkout and its checked-in portable ZIP include the one-line output-path diagnostics. The tagged research release, browser trial and private CI recipe still use the original ZIP with SHA-256 `46ee57302bb9466caea05e6b2f20ab2ae2b5e6a5cf0a5651d0d307fddf1c5c8a`. In that release, requesting an existing output path preserves the file and prints a Python traceback. [Original research release](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-diagnostic-research-v1.0.0)

## Binding and field semantics

The reader checks the archive's uploaded-file SHA-256 and byte count and the reported case-source SHA-256 against the submitted bytes. It checks the single-case/profile association, report and solver rosters, per-solver run identity, declared physical units, convergence, original summary and verifier status. Local receipts contain the original input and ZIP hashes. These bind the supplied files to one another. The archive itself is not independently signed or authenticated by this tool.

The supported contract is the v1 custom-run CSV export for `pf-basic-v1` or `pf-qlim-v1`, reporting PowerIO 0.12.5, with zero declared bus-type restatements. The reader accepts literal finite numeric matrices in the original bus, generator and branch order, positive integer bus IDs, energized PQ/PV/slack buses, and original AC generator/branch records. It ignores numeric generation costs. Executable case construction, unknown matrices or rewritten bus controls produce an indeterminate review. Other formats, distributions, converter versions and profiles require their own identity and model checks.

Bus tables align by original ID. The versioned PowerIO mapper assigns native generator IDs including occupied load/shunt names and maps directed parallel circuits by source-row occurrence. Missing, extra or duplicate identifiers abstain. CSV order can vary independently of original source order. The review aggregates online P/Q by bus and checks both directed terminals on every original branch row. For eligible online generators, an individual unit's allocation within a bus is outside the scored quantities. A full generator table may include original offline generators only at zero output. This bridge reuses the existing UID mapping, hosted-result numerical reader and v1.1.0 source reviewer.

## Results from three previously collected archives

These are retrospective measurements of seven exports from three deliberately selected custom cases. The computations consumed the original archive bytes and source files. Their raw contents, run IDs and URLs remain private. [Sanitized measurement receipt](historical-measured.json)

| Original submitted case | Solver | Hosted status | Independent source decision |
| --- | --- | --- | --- |
| RTS 24, basic | MATPOWER | verified | accepted |
| RTS 24, basic | pandapower | verified | accepted |
| Two-bus parallel fixture, basic | MATPOWER | verified | accepted |
| Two-bus parallel fixture, basic | pandapower | verified | inconsistent, branch 2 sending-end Q |
| IEEE 57 with halved reactive ranges, Q limits | MATPOWER | verified | accepted |
| IEEE 57 with halved reactive ranges, Q limits | pandapower | failed | inconsistent, bus 3 local PV control |
| IEEE 57 with halved reactive ranges, Q limits | Surge | failed | inconsistent, bus 3 local PV control |

At the two-bus fixture's source branch 2 sending end, the pandapower export reported **20.9123956562 MVAr**. Reconstruction from the reported phasors and the original branch gave **14.5469956562 MVAr**, a gap of **6.3654 MVAr** or **0.063654 pu** on system base. The largest ordinary nodal scheduled-injection mismatch was 1.43e-15 pu. The discrepancy is specific to reported terminal power under the original source convention. The hosted verifier retained its own verified status.

On IEEE 57 at bus 3, the nearest admissible target-voltage mode required **0.985 pu**. The two exported magnitudes were **0.9844394766909436 pu** (pandapower) and **0.9844394766909444 pu** (Surge). Their ordinary nodal and terminal residuals remained below 3e-14 pu. The local Q-limit control check identified a voltage gap of about **5.60523e-4 pu**. A differing policy for retaining or releasing a PV limit can produce such a pattern. The archive alone cannot identify the implementation cause or establish a platform defect.

## Reproduction

`example.py` constructs two unequal parallel lines and a reversed line between nonconsecutive bus IDs, with multiple generators, an offline unit, and shuffled result rows. Flat 1 pu phasors and known charging give exact reactive powers of -1, -2 and -3 MVAr at the corresponding ends. The regression suite checks independently known results, corruptions, file binding, result conflicts, unit changes, identity ambiguity and unsupported source input.

```sh
python -m unittest discover -s gridwork-acpf/research/diagnostic_extension/arena_bridge -p "test_*.py" -v
```

CI rebuilds the portable archive, compares it byte for byte, extracts the actual shipped artifact, and executes its commands on Linux and Windows. The public synthetic data establish portable reproduction. Access to the private original exports is necessary for independent reconstruction of the historical measurements.
