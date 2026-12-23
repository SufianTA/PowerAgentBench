# Released CLI scale trial on synthetic radial AC cases

The shipped reviewer accepted all 15 clean exports. For each of 15 changed exports it returned exit 2 and identified the correct receiving-end reactive power, bus pair and absolute error of 2.5 MVAr (0.025 pu). All five maximum residuals on each clean receipt were zero.

| Buses | Lines | Source bytes | Clean ZIP bytes | Changed ZIP bytes | Clean median seconds (range) | Changed median seconds (range) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 32 | 31 | 3,189 | 4,446 | 4,446 | 0.470 (0.451–0.680) | 0.482 (0.438–0.515) |
| 256 | 255 | 26,535 | 27,817 | 27,816 | 0.540 (0.475–0.580) | 0.520 (0.479–0.548) |
| 2,048 | 2,047 | 220,941 | 234,784 | 234,783 | 0.774 (0.707–0.927) | 0.749 (0.700–0.850) |

Five end-to-end wall times per cell on one HP Pavilion x360 Convertible 15-er1xxx with an Intel Core i5-1235U, 12 visible logical processors and 8,268,537,856 bytes of visible physical memory. Windows 11 build 26300, AMD64, CPython 3.12.10. The clock covers interpreter launch, source and ZIP reads, review, receipt write and process exit. Generation, release extraction and harness validation occur outside the timer. Each invocation uses a fresh interpreter with bytecode writes disabled. Size order rotates and variant order alternates. Every invocation is included, including the first one. OS disk caches and other machine activity were uncontrolled. These selected sizes describe this workload and host.

## Analytic construction

Bus 1 supplies a binary tree at 1 pu. Each subsequent bus $k$ connects to parent $\lfloor k/2\rfloor$ through a series impedance of $(1+j)/32$ pu. Every leaf draws current $(1-j)/N$ pu, where $N$ is the bus count. An edge feeding $L$ leaves therefore carries $(1-j)L/N$ pu. Its voltage drop is real and equals $L/(16N)$. The generator propagates these drops from the root. Loads and both terminal powers follow directly from $100 V I^*$ on the 100 MVA base, using outward current at each terminal. All voltages, component currents and supplied powers are binary fractions representable at the three tested sizes. The clean and changed exports share identical source data and phasors. The changed archive adds 2.5 MVAr to the receiving-end Q on the last line. Its endpoints are 16–32, 128–256 and 1,024–2,048 respectively.

The oracle is independent of the reviewer. It uses the downstream leaf count and fixed edge impedance to supply exact complex voltages and powers. One synthetic solver label and synthetic original verification status implement the export contract for this experiment.

## Reproduce

Download the [93,823-byte release ZIP at the tested revision](https://github.com/SufianTA/PowerAgentBench/blob/3f933d26acbca88575630df3495fdd000ebb35e3/gridwork-acpf/research/diagnostic_extension/arena_bridge/PowerArena_Source_Review.zip). Its SHA-256 is `46ee57302bb9466caea05e6b2f20ab2ae2b5e6a5cf0a5651d0d307fddf1c5c8a`. From this directory run:

```sh
python scale_trial.py path/to/PowerArena_Source_Review.zip new-trial
```

The harness requires Python 3.10+ and its standard library. It verifies the ZIP digest, extracts the portable release, generates all six fixture archives and executes its top-level `review-export.py`. It creates a fresh directory with all source files, archives, individual receipts and a combined JSON record. The six ZIPs have fixed timestamps, entry order and uncompressed storage. The harness exits 0 only when every attempt matches the physical oracle, identity checks and expected exit code. A failure remains in the output record.

[measurements.json](measurements.json) contains the actual invocation order, 30 wall times in nanoseconds, exit codes, input sizes and digests, and all six distinct full CLI receipts. Each attempt points to its receipt by SHA-256. Receipt hashes cover the bytes written by the CLI, including the host's line endings. Two preliminary launcher attempts stopped before any reviewer process started, one when the release pin rejected a different local ZIP and one when the shell supplied an incomplete argument list. Neither produced a timing. The pinned measurement run completed all 30 invocations.
