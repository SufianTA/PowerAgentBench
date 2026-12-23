# Native pandapower release transfer and RTS24 correction

Two published pandapower revisions, 3.5.5 and 3.5.6, each converged on the three fixed source networks under basic and Q-limited settings. The historical PowerGrid service accepted 8 of the 12 resulting states. All four failures used IEEE RTS24. The native voltage, angle, bus generation and both end-flow vectors were numerically identical across releases in every paired cell. The trial demonstrates a shared conversion discrepancy in these release/case combinations. It does not establish a patch-to-patch regression, a population frequency or a PowerArena score.

| Source | Native profiles | Admission for 3.5.5 and 3.5.6 |
| --- | --- | --- |
| Historical 2-bus unity-tap fixture | Basic, qlim | Both accepted |
| PYPOWER case6ww | Basic, qlim | Both accepted |
| PYPOWER case24_ieee_rts | Basic, qlim | Both inconsistent |

The [predictions](PROTOCOL.md) preceded native execution. Both environments used the same PYPOWER inputs, NumPy, SciPy and pandas versions. Every HTTP reply acknowledged the submitted body digest. All 12 original request bodies retained their decisions when replayed against corrected service commit `c713b8196995238f1b4d701a84daa15c2115e1b0`. The source data attribution is in [PYPOWER-LICENSE.txt](PYPOWER-LICENSE.txt).

## Where the original result diverged

Independent PYPOWER sparse terminal admittance matrices evaluated on the returned native phasors isolate all discrepancies above 1e-6 pu to RTS24 source rows 7, 14, 15, 16 and 17 (1-based). These five unshifted, uncharged transformers connect the 138 kV source end to the 230 kV destination, with a 1.02 or 1.03 tap. Their native HV/LV reports were already projected into the correct source order. All 33 line rows matched. For example, native basic source-end Q on branch 9→12 was −11.147527 MVAr; the original network requires −74.523543 MVAr at the same phasors. With the same tap placed on the opposite end instead, both terminal P/Q vectors across all 38 branches agree with the native reports to 1.76e-14 pu. This identifies the effective electrical change in the tested default-converter path.

For a real tap `t` at the source end of a zero-charging transformer, reverse the branch labels, replace the tap by `1/t`, and replace the series impedance by `t² z`. This swaps the row and column labels of the two-port admittance while preserving its physical terminal currents. The original and transformed PYPOWER port powers agree within 1.78e-15 pu on both archived RTS24 voltage states.

## Independent interventions

Both releases produced the following outcomes. “Aggregate” represents source PV units sharing a common voltage target as one local regulator with the summed capability. The source case used by the service stays unchanged.

| Converter settings | Basic measured terminal error and decision | Q-limited measured terminal error and decision |
| --- | --- | --- |
| Published defaults | 0.697941 pu, inconsistent | 0.672263 pu, inconsistent |
| Tap correction only | 1.93e-14 pu, accepted | 2.11e-14 pu, inconsistent on local PV control |
| Aggregate only | 0.697941 pu, inconsistent | 0.697941 pu, inconsistent |
| Both controls | 1.93e-14 pu, accepted | 1.93e-14 pu, accepted |

After correcting the transformer representation, five aggregate-policy witnesses remained in Q-limited mode at buses 1, 2, 15, 22 and 23. As one example of the original mismatch, RTS24 bus 1 had four online units and aggregate Qmax of 80 MVAr. The default native Q-limited output reported 10 MVAr at 0.95479846 pu for a 1.035 pu setpoint. Matching the source's **bus-level** control contract removed these remaining witnesses. This experiment does not validate per-generator reactive dispatch, costs or market behavior.

## Use the adapter

From a Python process with the `gridwork-acpf` directory on its import path:

```python
import numpy as np
from pandapower.converter.pypower.from_ppc import from_ppc
from regulation_audit.pandapower_adapter import prepare_pandapower_case

native_case, rows = prepare_pandapower_case(source_case)
# Set aggregate_pv=True only when a bus-total shared-PV contract is intended.
for name in ("bus", "gen", "branch"):
    native_case[name] = np.asarray(native_case[name], dtype=float)
net = from_ppc(native_case, f_hz=60, validate_conversion=False)
```

Pass JSON-style standard MATPOWER v2 row lists. Native conversion requires positive finite nominal voltages. Tap normalization handles energized, unshifted, uncharged, off-nominal transformers oriented from lower to higher nominal kV. It raises for unsupported reversed transformer extensions. The returned deep copy and 1-based row provenance leave the source untouched. When reading native results, use the source-row lookup and compare original bus endpoint IDs with native line sides or transformer HV/LV buses. Swap the **two power pairs** when their endpoint identities are reversed. Each is power injected into that terminal, so retain its original sign. The [native mapper](measure.py) performs this verification, including parallel branches.

Enable `aggregate_pv=True` only on a standard AC-only case without generator cost rows when the original colocated online PV units share a setpoint and use finite numeric generator fields, including both Q bounds. Signed infinity strings, unbounded limits and nonrectangular capability curves raise a descriptive error for a group. Each returned aggregate references its full 1-based source-generator row list. Preserve the original case for the independent HTTP assessment.

## Reproduce and inspect

- [Prospective release run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51277776685) and [complete numerical receipts](native-receipts.zip). The archive includes the original cases, all 12 native vectors and mappings, HTTP replies, package versions, wheel hashes, source-module hashes and paired comparisons.
- [Crossed diagnostic run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51278566146) and [complete diagnostic receipts](diagnostic-receipts.zip). The archive includes every branch's raw and reconstructed P/Q at both ends, every intervention's mappings and candidates, and the service replay.
- [Promoted adapter CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51279156933) runs source-preservation tests, checks pinned native outcomes and repeats the service replay. The workflow installs both releases in isolated environments and checks out the service by exact commit. [Workflow](../../../../.github/workflows/gridwork-revision-pandapower-diagnostic.yml).
- [Machine-readable result summary](summary.json), [shipped adapter](../../../regulation_audit/pandapower_adapter.py) and [physical invariants](../../../regulation_audit/test_pandapower_adapter.py).

The release trial and the crossed controls above ran offline. A subsequent [hosted PowerArena comparison](../hosted_rts/OFFLINE_COMPARISON.md) reconciles RTS24 against both platform solver exports. The tap-normalized local state agrees with hosted pandapower to 6.67e-16 pu in voltage magnitude and 5.05e-12 MVAr in branch reactive power.
