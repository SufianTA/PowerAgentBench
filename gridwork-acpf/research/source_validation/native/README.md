# Native transformer conversion on seven public test networks

On the 59-bus Australian model, pandapower's stock converter produced finite voltages and branch powers. At the sending end of source branch 118, bus 20, it reported **799.980739 MVAr**. The source circuit at the native solution's own voltage requires **4,710.931422 MVAr**. The previously published tap-only conversion reduced the largest discrepancy across all 552 terminal components from **3,910.950683 MVAr to 1.95 × 10⁻¹¹ MW or MVAr**. Both native exports still had missing generator reactive-power observations. The source auditor abstained on both.

Seven unchanged MATPOWER 8.1 case functions supplied the original matrices. For each we attempted native MATPOWER 8.1 and stock and tap-only pandapower 3.5.6 at the original load. The seven cases were selected by inspecting their source features and had not been in the project's three-case native pandapower release study. The 21 primary outcomes comprise **11 accepted, six indeterminate, one inconsistent, two nonconvergent and one explicit adapter refusal**. Each successful HTTP assessment binds the request bytes to the result.

[Preregistered primary protocol](PROTOCOL.md) · [Complete numerical ledger](summary.json) · [Executed native workflow](https://github.com/SufianTA/PowerAgentBench/actions/runs/51427264471) · [Raw records](native-receipts.tar.xz) · [Source credits](SOURCE_CREDITS.md)

## Primary results

Each error below is the maximum absolute P or Q component on either end of an original source branch, computed from that candidate's own voltages. Branch powers use the MATPOWER terminal-injection convention, including for reversed native endpoint order. The cutoff is 1e-6 times the case MVA base. An HTTP assessment also checks source injections, generation and voltage regulation.

| Case | MATPOWER source decision | Stock pandapower source decision and maximum error | Tap-only pandapower source decision and maximum error |
| --- | --- | --- | --- |
| Australian case59 | Accepted | Indeterminate, 3,910.95 MVAr | Indeterminate, 1.95e−11 MW/MVAr |
| French case1888rte | Indeterminate, PV bus 58 has no online generator | Newton did not converge in 50 iterations | Newton did not converge in 50 iterations |
| New England case39 | Accepted | Accepted, 1.11e−11 MW/MVAr | Accepted, identical |
| IEEE case118 | Accepted | Accepted, 2.56e−12 MW/MVAr | Accepted, identical |
| Zhang distribution case118zh | Accepted | Accepted, 1.70e−12 MW/MVAr | Accepted, identical |
| Illinois case_ACTIVSg200 | Indeterminate, PV bus 78 has no online generator | Indeterminate, 1.17e−11 MW/MVAr | Indeterminate, identical |
| IEEE case300 | Accepted | Inconsistent, 1,204.66 MVAr | Refused at charged, low-to-high transformer row 382 |

All 18 eligible Australian transformer rows exceeded the cutoff on the stock state. All cleared it on the corrected state. Stock pandapower differed from the independent MATPOWER solution by up to 0.214308 pu in voltage magnitude and 731.582 MVAr at a terminal. With tap-only normalization these maxima were 4.93e−12 pu and 1.61e−8 MVAr. The latter comparison evaluates each engine at its own solution.

The four control cases had zero eligible rows. In each, the maximum differences between stock and tap-only were exactly zero across voltage magnitude and both terminal P/Q pairs. This includes 11 equal-nominal-kV off-nominal taps in case39, nine off-nominal taps in case118, 15 offline branches in case118zh and 11 offline generators in case_ACTIVSg200. On case118zh all 15 offline branch rows reported zero in all four components in both adapters. On case300 the stock converter exceeded cutoff on 16 rows. Its worst component was sending-end Q on row 337 at bus 3, with −61.686706 MVAr reported and 1,142.975027 MVAr reconstructed. The source has 14 in-scope reversed off-nominal rows and two out-of-scope charged rows, 382 and 385. The released adapter declined the entire input.

## Why the Australian generator reports were incomplete

All 19 original generator rows have infinite Qmax, negative infinite Qmin and infinite Pmax. In both native pandapower runs, all 18 non-slack `res_gen.q_mvar` readings and the corresponding 18 `res_bus.q_mvar` readings were NaN. The slack `res_ext_grid.q_mvar` and all terminal P/Q were finite. These are values from native pandapower result tables before the study exporter aggregated generators. We submitted JSON null at the 18 missing observed bus-generation Q fields and kept their native NaN markers in the ledger. No missing Q was inferred.

A separate diagnostic held the tap-only conversion, load, solver and disabled limit enforcement fixed, and changed only declared infinite limits in a copy of the converter input. Every complete or partial state was checked against the original unbounded source. [Diagnostic protocol](BOUND_DIAGNOSTIC.md) · [Bound control ledger](bounds-summary.json)

| Converter input | Finite native gen Q | Finite native bus Q | Finite native slack Q | Original-source audit |
| --- | ---: | ---: | ---: | --- |
| Original limits | 0/18 | 41/59 | 1/1 | Indeterminate |
| Replace only Q bounds by ±1,000,000 MVAr | 18/18 | 59/59 | 1/1 | Accepted |
| Replace only Pmax by 1,000,000 MW | 0/18 | 41/59 | 1/1 | Indeterminate |

Both controls reproduced every primary tap-only voltage magnitude and terminal P/Q component exactly in the same run. Thus finite Q-bound encoding was sufficient here to restore the missing native result fields with the same electrical state. The bounds intervention is a diagnostic experiment. The primary measurement uses the original bounds.

## French initialization follow-up

After the two flat-start failures, a four-cell follow-up initialized the two pandapower arms on case59 and case1888rte from the untouched source bus voltage magnitudes and angles. The MATPOWER comparison states were reused. The source-initialized French stock arm again failed after 50 iterations. Tap-only converged. All 166 targeted rows in its state agreed with source equations within 1.29e−11 MW/MVAr. Two other rows exceeded the threshold. Both are same-nominal-kV, unity-magnitude phase-shifting branches with nonzero charging. Row 1899 has a +4.66° shift at 225 kV and row 2108 a −9.95° shift at 380 kV. The latter had the largest remaining component difference, 0.733010 MVAr at source-end bus 431. Its native output was 95.642916 MVAr. The source required 94.909905 MVAr. The source auditor still abstained at bus 58. The corrected and MATPOWER solutions differed by up to 0.001096 pu and 4.69146 MVAr. A paired stock-versus-corrected estimate on this case remains unavailable.

Australian conclusions replicated under source initialization. Stock again exceeded the cutoff on all 18 targeted rows, and all cleared it after correction. Both native generator reports retained their 18 missing Q values. [Initialization protocol](SOURCE_START_PROTOCOL.md) · [Follow-up ledger](source-start-summary.json)

## Reproduction and audit trail

Extract the records and verify locally with the Python standard library from this directory.

```sh
tar -xJf native-receipts.tar.xz
python verify.py ledger
python verify.py ledger/source_start
```

The compressed archive SHA-256 is `719f514cd32a39bcf8c7421ca14e9aa57110c85f109ef30b93bde858d56d1c60`. It contains every file from the final workflow artifact and previous run summaries under `history/`. The unmodified final GitHub Actions artifact ZIP SHA-256 is `8d5913d6da7d4ccaa3c25b3d3f50e93e91fb849d20dfc207925939c5f940ce93`. Each ledger records input hashes and all attempted cells. Every converged projected candidate has source row identities, original-source terminal reconstructions and a bound HTTP receipt. Native pandapower tables include the actual result columns and mapping. The `.mat` files contain original source matrices or native MATPOWER solved matrices. See the source credits for original case authors, licenses and case-specific citations.

The independent offline check recalculated **22,376 primary terminal components** by direct scalar complex arithmetic, compared them with PYPOWER's sparse admittance results, and verified 18 original-source HTTP bindings. The largest scalar/sparse difference was 3.48e−10 MW or MVAr. It also verified paired maxima, two diagnostic controls, and 21,904 terminal components across the source-initialized ledger, which includes two reused MATPOWER references.

The [first run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51426008458) stopped the Australian source reader on infinite Pmax. The [second](https://github.com/SufianTA/PowerAgentBench/actions/runs/51426355734) preserved the bound, archived native tables and exposed a JSON serialization failure on missing generator Q. The [initial source-start execution](https://github.com/SufianTA/PowerAgentBench/actions/runs/51426717379) used that same reader. The [next run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51426849159) preserved NaNs as explicit null observations and assessed the finite fields. The [final run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51427264471) repeated both protocols and executed the new generator-bound controls. These engineering repeats do not increase the number of independent test cases.

The nominal-load measurements apply to these versions, settings and named inputs. A fixed-case convergence failure has no inferred physical state. Agreement on target transformers leaves other modeling differences and incomplete native reports visible.
