# Measured switching thresholds

The smaller native regulating machine can supply +/-5 MVAr, the larger +/-40 MVAr and both together +/-45 MVAr. At the target voltage, 18.567543 MVAr of positive injection is required for the line alone.

| Representation | Predicted load Q range with bus 2 at 1.04 pu (MVAr) | Width (MVAr) |
|---|---:|---:|
| Smaller active row first, direct import | -23.567543 to -13.567543 | 10 |
| Larger active row first, direct import | -58.567543 to +21.432457 | 80 |
| Both active machines, equivalent | -63.567543 to +26.432457 | 90 |

All **36/36** native observations matched the predicted mode, voltage, angle, aggregate reactive output and four oriented branch powers at the registered tolerances. Every threshold was approached from both sides, at +/-0.02 MVAr. The maximum voltage difference across all measurements was 6.67e-16 pu. The observed movement depends on how much of the same physical nameplate capability the converter assigns to a regulator. These are demand intervals in one synthetic circuit.

In a full tagged checkout run `python gridwork-acpf/research/continued/boundaries/sweep.py verify gridwork-acpf/research/continued/boundaries/native.json` to recompute all counts from the measurements with Python's standard library. [Locked design](https://github.com/SufianTA/PowerAgentBench/commit/14345dd4ec6c1749b0a54329e24ba48fda447752) · [Native run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51450446131) · [All measured values](native.json)
