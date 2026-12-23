# External custom-run check

Use the literal [IEEE 57 half-range fixture](case57_qhalf.m) in PowerArena's public custom-case runner under the reactive-limits profile. This is an external replay selected after the primary study identified a missed case. Its outcome does not enter the held-out counts. Record the actually installed engines, termination and verifier status, native bus identifiers, and maximum absolute voltage-magnitude difference. Compare each pair at the same threshold of 1e−4 pu. Check the host's regulator diagnostics independently of the cross-solver difference. A rejection during input conversion, absence of a comparable result, or agreement below threshold are all reportable outcomes. No commercial reference is supplied for a custom case.

The independent paired controller experiment does not identify the proprietary host adapter's switching sequence. The fixture retains the source base-kV entries, bus setpoints, loads and active dispatch. Do not invent missing voltage bases to make an adapter run. Keep access URLs and raw uploaded-job output in the submitting user's custody.

## Regrade a downloaded archive

From the project's `gridwork-acpf` directory run `python research/regulator_transfer/grade_hosted.py PATH_TO_PRIVATE_ZIP` with NumPy and SciPy installed. The script checks the hosted upload hash against the committed fixture, requires the reactive-limits profile, rejects restated bus types, aligns bus IDs and compares voltage magnitudes across engines and against the controlled freeze-only and release-aware solutions. Its JSON output omits hosted receipt IDs. The custom runner provides verifier grades. It does not run the commercial reference pair on a custom upload.
