# What each method caught

On a deliberately balanced challenge of 24 synthetic AC exports, inspecting source-oriented terminal powers identified four numerical defects that the same physics checker missed when those reports were removed. The full checker correctly classified all 24 cases. Its strongest residual pointed to the altered bus or terminal in seven of the eight faulty numerical exports. Raw voltage comparison identified the altered bus on the eighth, a case where the full check's strongest symptom appeared at a branch.

![First-pass counts across four diagnostics](first_pass.svg)

| Frozen method | Correct decision /24 | False admissions /16 | False rejections /8 valid | Correct abstentions /8 | Numerical faults detected /8 | Numerical faults localized /8 | Median case time, μs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Convergence flag | 9 | 15 | 0 | 1 | 0 | 0 | 0.22 |
| Voltage magnitude | 10 | 13 | 1 | 2 | 1 | 1 | 5.19 |
| Physics, no terminal reports | 19 | 5 | 0 | 7 | 4 | 3 | 38.76 |
| Full physics | 24 | 0 | 0 | 8 | 8 | 7 | 32.52 |

“False admission” counts an accepted outcome for either an inconsistent export or an unsupported/ambiguous request. “False rejection” counts an inconsistent decision on an admissible state. Location scoring requires the top-ranked bus or terminal to match one of the deposited affected locations. It does not give credit for describing some downstream consequence. The scorecard keeps full three-way confusion counts and first-pass and repeated timing ranges. The warm timing column uses the median across cases of each case's median time over 11 repetitions on the original Linux runner. Scope checks exit at different points and the data comprise two small circuits. These timings do not establish general performance superiority.

## Evidence a reviewer can inspect

* In C09, swapping two parallel circuit exports preserved network nodal balance. On circuit 1 from bus 41, the correct active power was 51.0304 MW, while the export gave 31.5278 MW. The full diagnostic identified the affected terminal. Convergence, voltage and physics without terminal reports all admitted the candidate.
* In C17, exporting transformer powers using a unity tap changed its sending-end reactive power from 2.6304 MVAr to 26.7055 MVAr. Source and candidate voltages were identical.
* In C04 the reference had 0.7566373 pu voltage on bus 55, while the candidate had 0.2692582 pu. Both independently solved exactly the same 25 MW and 44.375 MVAr load on a lossless line. The voltage comparator rejected the alternative root by 0.4873791 pu. Low-voltage feasibility here is a statement about the steady-state equations; stability and operational acceptability were outside the test.
* C14 altered only the high-root bus-55 voltage magnitude by +0.04 pu. Full physics flagged a 9.9123 MVAr sending-end residual on branch 1. Voltage comparison identified bus 55 itself. A witness names the largest residual under the product's normal ranking; it can identify a measurement affected by another error. A paired voltage and source-terminal inspection is valuable when tracing an incident. Any improved localization policy needs a fresh prospective trial.
* Removing terminal reports additionally admitted C06 with a missing receiving-end row. It also missed four faulty exports: swapped parallel records, inverted receiving-end reactive power, nonzero power on a disconnected branch, and flow calculated with the wrong tap magnitude.

## The two reference circuits

The three-bus case uses a 125 MVA base. The regulated generator bus has both a shunt and local demand. Two unequal parallel lines join it to the fixed reference and a charged phase-shifting transformer feeds a PQ bus. A fourth, disconnected line must report zero flow. The generator calculates the powers needed to support a specified phasor vector and verifies every terminal independently in rectangular-current and polar-power coordinates.

The two-bus case fixes the slack to 1 pu and uses a purely reactive circuit with x = 0.5 pu on a 125 MVA base. For receiving voltage V = e + jf, the served complex load in pu is `[-f + j(e - e² - f²)] / x`. The two exact solutions in the trial have f = −0.1 and e equal to either 0.25 or 0.75. A separate dense Cartesian SciPy root calculation recovered both and also the three-bus state from a flat start. Its largest complex voltage discrepancy was 3.8e-16 pu. Its maximum complex terminal discrepancy was 3.33e-13 MVA. This independent numerical formulation checks the manufactured reference states. It is a same-team implementation.

## Evidence order and reproduction

| Stage | Immutable artifact |
| --- | --- |
| Method rules | [Diagnostic protocol commit](https://github.com/SufianTA/PowerAgentBench/commit/deaa297bad30e8e8c06efd5de1e83096e3f0490e) |
| Curator rules | [Challenge design](https://github.com/SufianTA/PowerAgentBench/commit/d459e2f76b4c4c5413136808cfa6609c0b1484c2) |
| Truth and data committed before evaluation | [Hidden-key, generator and input SHA-256 digests](https://github.com/SufianTA/PowerAgentBench/commit/8c367eb9db8db752f127d34f22aeaf16a3d932b2) |
| Opaque data delivered | [24 input envelopes](https://github.com/SufianTA/PowerAgentBench/commit/6e5dc048299fcb790db1bd1a037d3f3d14566f03) |
| All predictions deposited | [First-pass commit](https://github.com/SufianTA/PowerAgentBench/commit/f6b217c39ad9347acfc470e803038a2006d5091f) |
| Original answer key revealed | [Oracle disclosure](https://github.com/SufianTA/PowerAgentBench/commit/5017b490f8cf1cc9f695a0e28a9b3e734f1cf20d) |

Run these commands from this directory. Use the committed input and prediction files for the original score. NumPy and SciPy are needed for independent root recovery, and Matplotlib for the figure.

```sh
python generate.py /tmp/powergrid-recreated
cmp inputs.json /tmp/powergrid-recreated/inputs.json
cmp key.json /tmp/powergrid-recreated/key.json
python reference.py /tmp/powergrid-reference.json
python score.py ../predictions/first-pass.json --out /tmp/powergrid-score --figure
```

[Per-case decisions and locations](first_pass.csv) · [Confusion matrices and timing](score.json) · [Independent numerical recomputation](reference_results.json) · [Released oracle](key.json) · [Sealed anonymous inputs](inputs.json)

The answer-key and diagnostic authors used separate AI roles in the same environment. The curator knew the engineering contract and could read the public implementation. Labels remained concealed from the diagnostic role until its first predictions were committed. The data reuse two circuit families and include deliberate, high-signal errors. They support conclusions about these mechanisms. They do not estimate field accuracy or establish independent human reproduction.
