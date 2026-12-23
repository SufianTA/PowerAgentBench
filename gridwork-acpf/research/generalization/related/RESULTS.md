# Upstream converter comparison and generator-meter control

The official transformer fix passed the same twenty constructed networks as the archived Gridwork adapter. Both reproduced the IEEE 300-bus MATPOWER solution to numerical precision. Both agreed with the original French network's branch equations at their own voltages while disagreeing with MATPOWER's independently solved state. An isolated test of the native result validator identified an incremental diagnostic difference for a one-megawatt generator reading.

## Native results

Each column uses the largest absolute value over the four reported components at every original branch. All numerical maxima on the two public networks in this table occurred in a reactive-power component. The fixture column counts full-source acceptances. Every arm attempted the same 22 cases. The initial run recorded the release, adapter and corrected importer. A replication added the immediate upstream parent. The final run included stock-only readout controls and produced all four archived ledgers at the same harness commit. Its adapter reproduced all 22 initial per-case records exactly. The verifier checks input and MATPOWER reference identities across arms. [Protocol and literature](RELATED_WORK.md) · [Initial comparison](https://github.com/SufianTA/PowerAgentBench/actions/runs/51432162384) · [Four-arm replication](https://github.com/SufianTA/PowerAgentBench/actions/runs/51432620411) · [Final native comparison](https://github.com/SufianTA/PowerAgentBench/actions/runs/51432872890)

| Native implementation | IEEE 300 own-state peak, MVAr | IEEE 300 versus MATPOWER, MVAr | French 1,888 own-state peak, MVAr | French versus MATPOWER, MVAr | Fixtures accepted |
|---|---:|---:|---:|---:|---:|
| [3.5.6 stock](release.json) | 1,204.66173 | 164.39672 | No convergence | No convergence | 5/20 |
| [3.5.6 plus archived adapter](release-adapter.json) | 4.25e-11 | 1.81e-10 | 5.17e-10 | 4.69146 | 20/20 |
| [Immediate parent of official fix](upstream-parent.json) | 1,202.39238 | 319.60803 | No convergence | No convergence | 5/20 |
| [Official fix, ordinary import](upstream-fix.json) | 5.12e-11 | 1.90e-10 | 5.34e-10 | 4.69146 | 20/20 |

The parent and corrected commits both identify as development version 4.0.0 and used NumPy 2.4.6, SciPy 1.18.1 and pandas 3.0.6. The two 3.5.6 environments used NumPy 2.2.6, SciPy 1.15.3 and pandas 2.3.3. All used PYPOWER 5.1.19. With numeric packages held fixed, the official change moves the IEEE peak from 1,202.39 MVAr to 5.12e-11 MVAr and resolves the French nonconvergence. Separate testing of every edit inside the upstream commit would be needed to attribute all changes to individual lines. The minimum defensible claim for the adapter is reproducibility and compatibility for the archived 3.5.6 release under this fixed-tap profile. It adds no measured fixed-topology accuracy over the corrected importer here.

In the corrected French run both native solvers converged. The largest inter-solver gap is reactive power at the from end of original branch 1,415 (bus 1,321). The two voltages at bus 973 differ in magnitude by 0.001096 pu. Native `validate_from_ppc` returned false against MATPOWER. The source-oriented comparison separately shows terminal consistency and abstains on full admission because regulated bus 58 has no online generator. This supplies a local diagnosis and a control ambiguity. The evidence does not isolate that bus as the cause of the inter-solver gap. On the twenty fixtures, the default native validator agreed with the external accept/reject outcomes in every stock arm.

## One reading at a time

On the first 100 MVA two-bus fixture, three native versions received the same independently solved MATPOWER reference. The exported native result changed in one location between comparisons. The source model, voltage state, solver settings, remaining meter outputs and reference remained fixed. The P-only generator edit was designed after source inspection. Its prediction and control conditions were committed before this run. [Registered prediction](READING_CONTROL.md) · [Frozen measurement code](https://github.com/SufianTA/PowerAgentBench/blob/907626d0ac56090ccd12ac80f081754dab011e34/gridwork-acpf/research/generalization/related/native_compare.py)

| Isolated result-table change | Native Boolean, 3.5.6 / pre-fix / fixed | External source audit | Failed check |
|---|---|---|---|
| None | True / True / True | Accepted | None |
| External-grid P +1 MW | True / True / True | Inconsistent | Reported generator injection, 0.0100 pu |
| External-grid Q +1 MVAr | False / False / False | Inconsistent | Reported generator injection, 0.0100 pu |
| HV-terminal P +1 MW | False / False / False | Inconsistent | Reported terminal powers, 0.0100 pu |

In these versions the validator gathers the pandapower native generator table correctly, then initializes its active-power comparison from the reference PPC array. Consequently an isolated generator-P discrepancy cancels out in that comparison. The source-oriented checker compares the reported bus generation with the injection implied by the source network and observed voltages. This is a numerical comparator defect under a controlled export edit. Clean native power-flow calculations on this fixture remain consistent. [3.5.6 assignment](https://github.com/e2nIEE/pandapower/blob/fe517927858f8ffb8ef28db5a15f1a175f57dbbd/pandapower/converter/pypower/from_ppc.py#L623) · [Upstream fix assignment](https://github.com/e2nIEE/pandapower/blob/083ea0e52924f018d11168805d699c5dccc77ceb/pandapower/converter/pypower/from_ppc.py#L775)

### Minimal correction on the December development snapshot

At a fourth pinned revision, `9860f086ccfa9b3a578b5a7c5c6a536e832fa183`, changing the measured generator-P vector to the already-collected native result table resolved this discrepancy. The same reference, solver, environment and four exported payloads were used before and after the one-line change. The native decision for the isolated generator-P error changed from match to mismatch. The clean result continued to match, and both other perturbed results continued to disagree. The restored native export matched the clean request digest in each mode. The diff applies independently of changes to generator classification or transformer conversion. It is available on this fork. [Paired receipts](validator-paired.json) · [Applicable one-line diff](generator-active-power.patch) · [Executable regression](validator_regression.py) · [Successful paired CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51433654875)

## Reproduce

The path-filtered native workflow checks out the pinned MATPOWER and pandapower trees, uses separate Python environments, generates MATPOWER functions from the original twenty fixture matrices, runs native Octave references, and calls the unaltered public validator on each converged stock solve. The own-state checker and result projection reuse the original study implementation. Each linked ledger records all attempts, original file and normalized-case hashes, native converter hash, environment, threshold exceedances and maximum residuals. The Actions artifact for each arm also contains native MATPOWER input and result matrices, full review receipts and the Python dependency listing. [Native workflow](../../../../.github/workflows/native-upstream-comparator.yml)

Run `python gridwork-acpf/research/generalization/related/verify_comparison.py` from the fork root to check the archived ledgers with the Python standard library. To rerun the native matrix, use the named workflow or execute its shell steps in the declared clean environments. [Verification code](verify_comparison.py)

To reproduce the correction separately, check out the specified December pandapower revision, run `git apply --check /path/to/generator-active-power.patch` in it, then execute the before/after steps in the paired workflow. The workflow verifies that Python imports the exact editable checkout and that the native converter digest changes. [Paired workflow](../../../../.github/workflows/native-validator-regression.yml)
