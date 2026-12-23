# DC converter declarations in the solver and study service

At product commit `c713b8196995238f1b4d701a84daa15c2115e1b0`, an active five-MW DC converter line on the two-bus analytic fixture was ignored by the built-in solver, its scalar check and the durable study runner. The stored job and all four numerical rows reported success with the DC transfer omitted. Invalid statuses and incomplete rows produced the same false verification. A power-balance residual on the reduced equations cannot detect a source element discarded before formulation.

[Original CLI, NumPy and persisted-study receipts](baseline-receipts.json) · [Original CI run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51278725353)

## Repaired behavior

The shared validator checks MATPOWER DC-line row width, endpoints and binary status. Rows with status zero have no electrical effect. Active rows require converter terminal accounting outside the AC model and stop the solver before Newton iteration. The independent scalar evaluator and external auditor use the same boundary. A study retains the DC matrix in its normalized case, case digest, scaled load runs and shunt intervention runs.

| Source | CLI exit and numerical status | Scalar evaluation | Four durable numerical rows |
| --- | --- | --- | --- |
| No declaration, empty matrix, valid offline row | 0, converged | Passes | Verified |
| Active line, invalid status, incomplete row | 2, invalid_case | Raises source-specific error | Input error, no audit, no baseline/intervention comparison |

Each job was submitted through HTTP with a 202 receipt and polled to completion. All six finished with job status `succeeded`, which records that the worker completed the assessment. The four per-job numerical rows cover basic and limited-control profiles before and after a shunt intervention. The rejected cases had zero converged numerical runs. The returned downloadable result equaled the queried stored record for each job. Before repair all six case digests were identical. After repair the six documented representations have six distinct digests, and the no-extension digest is unchanged.

[Repaired CLI, NumPy and persisted-study receipts](repaired-receipts.json) · [Repaired HTTP/CLI run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51279032009)

## Source conversion and packaging

PowerIO 0.12.5 preserved the active and offline 17-column rows through parse, serialization, deserialization and MATPOWER emission on the native fixture. The corrected bridge retains the emitted matrix. It can also refuse a recognized nonempty declaration in a native `.m` source if the emitted case has no DC rows. A source feature already lost in an opaque upstream serialized input cannot be reconstructed from AC arrays alone. This trial covers the stated native MATPOWER declarations and PowerIO version.

The historical bridge received one emitted active converter row but still returned a converged result. The repaired bridge supplied the same row to the solver and obtained `invalid_case`. Both versions completed the comparison on the same inputs with zero conversion diagnostics. The packaged solver also returned exit 2 for the active fixture and exit 0 for the offline fixture in a read-only container with networking disabled. At commit `38b3da58e07adaf60fb34f596f50754d1227ddf8`, the same CI job passed 17 solver/study tests, six real-service tests and twelve regulation audit tests.

[Native PowerIO receipts](powerio-receipts.json) · [PowerIO comparison, tests and Docker execution](https://github.com/SufianTA/PowerAgentBench/actions/runs/51279691594)

## Reproduce

Check out the challenge scripts and a second copy of the product at the revision being measured. From the challenge `gridwork-acpf` directory with Python 3.12, run:

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3
python research/adapter_revision_trial/entrypoints/trial.py --product /path/to/product/gridwork-acpf \
  --sha 366d3296b9b36c438eee7dbccf01b8caf8ef4513 --out repaired.json
```

Add `--observe` to archive the known historical false verifications. The client exercises `run.py` with stdin, a NumPy caller, the scalar evaluator and real HTTP requests to a temporary on-disk SQLite store. Machine-readable outputs include the exact CLI input digests, failure reasons and intervention comparison fields.

## Interpreting previously completed jobs

The service preserves its historical SQLite results. For the tested service versions, the store's `case_json` contains the original JSON case submitted to the HTTP endpoint. Looking up the job or downloading it returns this case under `case` alongside the submitted request and the original numerical result. The trial checked the stored and downloaded cases against every submitted fixture, before and after repair.

If that stored case contains an active or malformed `dcline` and its old numerical rows say verified, resubmit its original `case` and `request` to the repaired service. Keep the old receipt with the new one for comparison. If an earlier PowerIO bridge erased the source rows *before submission*, the stored job contains no evidence of those rows. Its four-field result digest is also shared by genuinely AC-only cases. Without an externally retained original or independently verified provenance, those two situations cannot be distinguished retrospectively. For a known affected conversion, reimport the original native source through the repaired bridge before submitting it again.
