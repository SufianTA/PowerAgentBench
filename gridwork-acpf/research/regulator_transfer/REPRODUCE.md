# Reproduce the regulator-policy experiment

The [locked protocol](PROTOCOL.md) specifies both partitions. The [primary run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51270222670) executes the original MATPOWER case functions in GNU Octave, then runs both control policies from one unconstrained AC solution per operating point. Source matrix columns use MW, MVAr, degrees and per-unit magnitudes on each case's MVA base.

## Run

From the PowerAgentBench checkout at `caf715605608b994d36a7f0b25eae971641df26f`, install GNU Octave, Git and Python 3.12, then run the following in a POSIX shell.

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3 PYPOWER==5.1.19
git clone https://github.com/MATPOWER/matpower.git matpower-source
git -C matpower-source checkout --detach e6191418d34535cd5001ad8ea8c6cdb76d157926
export MATPOWER_ROOT="$PWD/matpower-source"
export CASE_OUT="$PWD/evaluated"
export STUDY="$PWD/gridwork-acpf/research/regulator_transfer"
export PYTHONPATH="$PWD/gridwork-acpf"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export CASE_NAMES='case14,case39,case118,case24_ieee_rts,case57,case300,case60nordic,case89pegase,case_ACTIVSg200,case145,case1888rte'
octave-cli --quiet "$STUDY/export_cases.m"
python -m unittest discover -s "$STUDY" -p 'test_experiment.py' -v
python "$STUDY/experiment.py" --partition development --matpower "$MATPOWER_ROOT" --case-dir "$CASE_OUT" --out development.json
python "$STUDY/experiment.py" --partition holdout --matpower "$MATPOWER_ROOT" --case-dir "$CASE_OUT" --out holdout.json
python "$STUDY/independent.py" --case-dir "$CASE_OUT" --out complementarity.json
python "$STUDY/normalization.py" --case-dir "$CASE_OUT" --matpower "$MATPOWER_ROOT" --out normalization.json
```

The MATPOWER checkout must match the specified commit. Each partition includes the SHA-256 of the original case function, the evaluated Octave JSON, and the exact Python input of each supported, transformed scenario. Formatting and Octave versions may change the evaluated JSON byte hash even when numerical inputs are equivalent. Each case has eight planned scenarios. A basic solve with a failed target or control round leaves its scenario in the output with an explicit status.

## Read the receipt

Each row identifies the network, demand multiplier and reactive-capability width multiplier. At width 1 the native capability values are preserved. At 0.5 the runner halves each finite online generator's interval around its original midpoint. The model applies a control policy only at original PV buses. A generator connected to an original PQ bus remains at its scheduled injection. The slack absorbs residual imbalance under both policies.

The forecast runs after the common basic solve and before either constrained solve. Each arm receives the same original voltage seed and bounds. Both use simultaneous switching and warm-start each new inner problem from the preceding voltages. The control mask starts empty. There are no random tie-breaks. The sole experimental change permits previously clamped regulators to resume voltage control in one arm. A repeated mask, exhausted control budget, stalled line search or missing nonlinear solution remains visible in the record.

The result records accepted Newton updates and attempted linear solves. A failed last factorization or stalled step counts as an attempted solve even when no update was accepted. Arm costs are incremental after the shared basic solution. `trace` lists additions, releases, inner status, and accepted updates per operating point. `primary_label` is null whenever the paired comparison cannot be interpreted under the protocol. Source diagnostics and wrong-direction bus IDs are retained. The scalar electrical audit also checks the reconstructed Q at every frozen PV bus against its assigned bound.

## Reproduction history and independent sensitivity

Both primary deterministic experiments completed at `e59135f84a1c9762dce26a2861ab5192ccab70d9`. The ancillary independent stage in that run stopped on an outdated function signature after the primary results were emitted. The [secondary run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51270826636) used the corrected independent audit and completed all 32 planned independent trials, plus 16 explicitly exploratory normalization scenarios. The [exact original and secondary measurements](results/) remain separate.

The exploratory analysis changes only original PV buses with no online generator to PQ. This affected 11 buses in ACTIVSg200 and four in RTE1888. The eight RTE PQ buses that have scheduled online generators remain PQ. The script verifies both original file hashes and reverses the source transformation to prove that no other source field changed. All eight ACTIVSg200 comparisons yielded the same operating point for the two policies. Of eight RTE comparisons, one was concordant, one materially differed and six were unresolved. The native-demand, native-capability RTE case had a material voltage discrepancy at bus 1321 that the early screen missed. These rows are excluded from the locked primary metrics.

| Partition file | Attempts | Original JSON SHA-256 |
| --- | ---: | --- |
| `development.json` | 24 | `b72a56fb05f27ff2c5ce8cb955b71804c805d1789bb2ca9c752a06e3554beed4` |
| `holdout.json` | 64 | `69109c443673f1b77840d57d2bcd0ea50f7045d1a9b88c1eac8b2a0194215a31` |
| `complementarity.json` | 32 | `49dde86620ee0823d9d380f8e0cef5c429cb8dd21c09257af40bd188d40c41e4` |
| `normalization.json` | 16 | `4c5cc0b0cc4dc16a88bde2b302317e736cbc3488ef145b18d6e8ca2f32717713` |
