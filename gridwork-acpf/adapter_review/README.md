# Review an AC power-flow adapter change

PowerGrid grades the candidate phasors and exports against their original MATPOWER source. It reports the largest violated check and the largest witness in each affected group. Each witness names a source bus or the original branch row and terminal, a physical quantity, the expected value, the observed value, and the tolerance. Python 3.10 or newer suffices. The reviewer runs offline and uses only the standard library.

## Five-minute reproduction

From the unpacked release or checkout, run:

```sh
cd gridwork-acpf
python adapter_review/replay_rts24.py rts24-review
```

This compares two recorded pandapower 3.5.6 basic-profile adapters on identical IEEE RTS-24 inputs. The default conversion fails. Its largest terminal violation is reactive power at the receiving end of source branch row 15 (bus 9 to 12). The original source and the candidate voltages imply 94.0975708 MVAr at that end, versus 24.3034766 MVAr reported. The corrected conversion passes. The largest overall violation of the original candidate is a different test at bus 9. It measures its scheduled reactive-injection discrepancy. These two witnesses answer different questions. Root cause on this case was established separately by the controlled tap intervention across five transformers.

The new directory contains the exact four JSON files submitted to the reviewer, file digests and review.json. A fresh directory is required for each run. Try `--version 3.5.5` to exercise the other native release. In `--profile qlim`, the isolated tap correction still leaves bus-control disagreements. Add `--aggregate-pv` to select the **separately recorded bus-total policy**, which changes generator-control semantics. This replay uses archived converged vectors, and does not install or run pandapower. The upstream subdirectory contains the provenance and methods for those runs.

## Explain an inconsistent export using a checked reference

From `gridwork-acpf`, the following built-in example checks a single stale voltage in a parallel-circuit export:

```sh
python adapter_review/review.py explain adapter_review/example/case.json adapter_review/example/phasor-fault.json --profile basic --reference adapter_review/example/new.json --reference-case-sha256 c0c2b74abfa119c84caddd4ececdf3a93b515fbc29bc28dd677dff43f24c8610
```

The candidate remains `inconsistent` (exit 2). Read `primary_witness` for the largest violated equation and `repair_sets` for the minimum reference-based substitutions that restore admission. This example restores the magnitude at bus 27 to its reference value. Original numerical inputs are retained. `--bundle NEW_DIRECTORY` records the input bytes, hashes and report.

The comparison requires a reference that passes the same source model, controls and tolerance. A reference envelope may supply `input_sha256` for the original case file's exact bytes. For a raw reference, separately obtain its original model's canonical SHA-256 using `hashlib.sha256(json.dumps(case,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()` and supply that digest. The binding is only as trustworthy as your knowledge of the reference source. A different operating condition, model or profile needs its own assessment. Hex digests must be lowercase.

`already_accepted` covers independently valid candidates, including an alternate admissible solution. `candidate_indeterminate` and `reference_unavailable` withhold attribution. When scalar discrepancies are sparse, the command tests every eligible one-field reference substitution, then every two-field substitution if all singles fail. It preserves all equally small admissible sets. `single_restoration` and `joint_restoration` mean that a unique minimum set in this experiment restored admission. `ambiguous_restorations` means several did. `no_restoration` means the tested substitutions did not suffice. `search_budget` avoids a family-biased shortcut if the differences are too numerous.

The default maximum of 12 differing fields permits at most 78 extra full physics checks. `--max-fields` accepts integers 1–24. At 24 the worst case is 300 extra checks. Magnitudes, wrapped angles, aggregate generation and both source-oriented terminal powers are compared on aligned identities. A noise floor of 0.001 times tolerance and a 64-epsilon relative floor suppress immaterial numeric differences. Reference conditioning does not establish which software stage introduced an error. Bus generation diagnoses concern the reported aggregate.

## Bring an adapter result

Pass the original case and the raw candidate, or the existing PowerGrid solver envelope. Bus IDs locate voltage and generation records; branch arrays retain original MATPOWER row order and terminal orientation, including a zero row for an offline branch. Check original declarations such as dcline before conversion. An adapter that dropped source equipment before submission has removed evidence the checker cannot reconstruct.

```sh
python adapter_review/review.py one adapter_review/example/case.json adapter_review/example/old.json --profile basic --reference adapter_review/example/new.json
python adapter_review/review.py pair adapter_review/example/case.json adapter_review/example/old.json adapter_review/example/new.json --profile basic --old-revision v1 --new-revision v2 --bundle parallel-review
```

The portable two-circuit fixture has unit phasors at both ends on a 100 MVA base. Its series currents vanish. Half of each circuit's charging susceptance is seen at each terminal. The expected reactive powers are −1 MVAr and −2 MVAr per end. The older synthetic export exchanges the circuits’ reported powers. Both bus voltages and net injection still match. The full checker localizes the first failed terminal as branch 1, from bus 11, with expected −1 and observed −2 MVAr.

Use `pair` when both revisions use one source and one profile. Use `diff OLD_CASE OLD_SOLUTION NEW_CASE NEW_SOLUTION --old-profile PROFILE --new-profile PROFILE` when either may differ. Both commands produce the same evidence format. A separately tasked AI participant identified a seeded 6.125 MVAr error with the original explicit interface and reported the repeated same-case arguments as friction. The shared-source command was added in response. Its output is regression-tested against the original invocation.

The first example exits 2, the second exits 0. For one state, exit status is 0 (accepted), 2 (inconsistent) or 3 (indeterminate). In diff mode the exit status grades the newer state; both decisions remain in the output. An active unsupported DC converter leads to indeterminate. A case digest in a solver envelope is checked against the original supplied bytes. A reference of unknown origin cannot establish cross-solver disagreement. The optional reference comparison abstains on mismatched pairing while the independent physical result remains available.

## Read a result

* `methods.physics.worst_by_check.terminal` identifies the largest terminal component error. A measured power is positive when it enters the named circuit terminal.
* `source_fields_changed` reports differences in source JSON values, including row order. Only source-aware equivalence checks can establish that two model encodings describe the same circuit. `old_revision` and `new_revision` are caller-supplied labels.
* `magnitude_comparison` compares per-bus voltage magnitudes to a reference. Two different feasible AC roots can produce a voltage difference without either candidate failing the independent check.
* `witness` localizes a numerical consequence. A stale bus voltage can surface first as a branch flow error. Use an isolated model change to establish the physical cause.
* The common tolerance defaults to 1e-6 per unit for voltage magnitude and power on the source MVA base, or radians for a slack angle. The aggregate local-PV check uses distance to its admissible graph. Small residuals give no general bound on voltage error or system stability.

## Maintainer integration

Keep the source case from before conversion and record converter revision, native solver version and control profile with the candidate. Run `diff` in CI on matched old and new archives; retain the bundle. Open the original branch row and terminal for any flagged output. For a change to generator policy, compare basic and Q-limit profiles separately and record which policy each candidate actually enforced. An indeterminate verdict needs the missing capability or data before a numerical interpretation.

```sh
python -m unittest discover -s adapter_review -p 'test*.py' -v
```

The first-pass blind scores are in research/lab_program/predictions/first-pass.json in the full repository. The initial comparison protocol, predictions and timing remain unchanged. The release adds per-check secondary witnesses to the same judgments. CI compares all primary verdicts, locations, reasons and numerical witnesses with the frozen record.
