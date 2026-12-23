# AC regulator contract at its numerical boundaries

The shipped HTTP auditor matched **27/27 frozen control and input-contract predictions** on a pinned service build. In a separate analytical challenge it matched **9/9 predictions near a two-bus voltage-collapse fold**. Replaying both on the DC-line scope revision preserved every submitted payload digest, HTTP decision, extracted witness metric and analytical certificate. These are 36 constructed cases tested twice.

| Experiment | Product commit | Accepted | Inconsistent | Indeterminate | Run |
|---|---|---:|---:|---:|---|
| Control edges | `2dc6b39608b7f18c47fadf83f1f0fa6696f9c941` | 12 | 9 | 6 | [Baseline CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51277721914) |
| Voltage fold | Same baseline | 5 | 4 | 0 | [Fold CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51278077179) |
| Both suites | `c713b8196995238f1b4d701a84daa15c2115e1b0` | 17 | 13 | 6 | [Revision CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51278236845) |

## What was tested

The first manifest froze predictions before authoring or executing its fixture generator. Only the published contract was used for its design. Cases use closed-form, lossless-network phasors with no solver or auditor imports. The test intentionally reverses two result bus IDs relative to the source bus order. It exercises zero-width and one-sided reactive limits, inclusive threshold equality, changes of system power base, co-located online/offline regulating units, disconnected energized islands, a closed inter-island tie, wrapped slack angles, invalid and absent references, out-of-service bus voltages, phantom generation, malformed convergence evidence and reversed reactive limits. Each failing PV-distance prediction also required localization to original bus 211. The endpoint emits failing witnesses only, so accepted sub-tolerance distances were checked through their decisions.

The same physical reactive deviation of 0.00015 MVAr produced an inconsistent result on a 100 MVA base and an accepted result on a 200 MVA base at 1e-6 pu tolerance. Halving the latter tolerance restored the inconsistent result. The physical reactance and terminal powers were held fixed under the change of base. This illustrates how comparing a common tolerance across systems changes the absolute allowance in MVAr.

[First prediction lock](https://github.com/SufianTA/PowerAgentBench/commit/792c08cff4ac84b570e580371484814d80973fa4) · [Projected HTTP receipts](baseline.json)

## Why a passing residual does not establish solvability

The second protocol was frozen after the first experiment but before any fold case ran. The system uses a 1 pu fixed slack, a lossless series reactance `x=1/4`, a 128 MVA base and one constant-power receiving bus. For its complex voltage `V=a+jb`, power entering the line at that bus has components

```text
P_to = (128/x) b
Q_to = (128/x) (a² + b² − a)
```

A 64 MW load fixes `b=−1/8`. At a reactive demand of `Qd`, real solutions for `a` exist exactly when `D = 1 − 4(b² + x Qd/128) ≥ 0`, and `a=(1±√D)/2`. The runner computes this discriminant with rational arithmetic and independently sends the candidate in the endpoint's polar representation.

| Source load | Analytical result | Observed HTTP decision |
|---|---|---|
| 88 MVAr | Two exact roots with real parts 0.25 and 0.75, separated by 0.5 pu in complex voltage | Accepted both roots. Rejected their midpoint with 0.25 pu mismatch. |
| 120 MVAr | One repeated root at 0.5. A point displaced by 0.000244140625 pu has 2.384185791015625e-7 pu Q mismatch. | Accepted the root. Accepted the displaced point at 1e-6 tolerance and rejected it at 1e-8. |
| 120.00006103515625 MVAr | Negative discriminant. At the fold voltage the mismatch is 4.76837158203125e-7 pu. | Accepted at 1e-6. Rejected at 1e-8. |
| 120.0009765625 MVAr | Negative discriminant. At the fold voltage the mismatch is 7.62939453125e-6 pu. | Rejected at 1e-6. |

A pass means the supplied state satisfies the supported checks at the requested tolerance. In this example it gives no guarantee of an exact solution, uniqueness, or an upper bound of the same numerical size on voltage error. The fold is an elementary two-bus result. The contribution is a runnable test of exactly which claims hold for the deployed API. The cases do not estimate the frequency of these phenomena on benchmark or operational networks.

[Fold prediction lock](https://github.com/SufianTA/PowerAgentBench/commit/6f683e24568f6b324c3b731362b26987b0fed4f0) · [Fold receipts and certificates](fold_baseline.json) · [Revision replay](repair.json)

## Reproduce

Use two checkouts so the original service runs unchanged. From a checkout of this repository use an environment with Python 3.11.18, NumPy 2.2.6 and SciPy 1.15.3. The recorded environment was Ubuntu 24.04. These commands select the test code independently of the product. Replace the product commit with the baseline hash in the table to reproduce the first version.

```sh
git worktree add --detach ../control-edge-tests f094fa6c1783c51e6c1bb7b2f66fd463e5bd32e1
git worktree add --detach ../control-edge-product c713b8196995238f1b4d701a84daa15c2115e1b0
python -m pip install numpy==2.2.6 scipy==1.15.3
python ../control-edge-product/gridwork-acpf/system/server.py --port 18765 --database edge-test.sqlite
```

With the service running, execute these commands in another terminal from the original checkout.

```sh
suite=../control-edge-tests/gridwork-acpf/research/adapter_revision_trial/control_edges
version=$(git -C ../control-edge-product rev-parse HEAD)
python "$suite/runner.py" --out control-edge-results.json --revision "$version"
python "$suite/fold.py" --out fold-results.json --revision "$version"
```

Both commands return nonzero on a mismatched expectation. Their output files retain each literal request, request-body hash, full HTTP response, prediction and observed result. Historical red/green claims must keep the original case definitions and decision thresholds.
