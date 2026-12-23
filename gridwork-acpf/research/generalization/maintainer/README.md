# Two pandapower converter regressions

This kit targets pandapower commit `9860f086ccfa9b3a578b5a7c5c6a536e832fa183`. The two patches can be applied together. Both tests use the native converter and a small in-memory case.

| Observation | Untouched checkout | With both patches |
| --- | --- | --- |
| An offline generator precedes the online unit at a PV or reference bus | Online row becomes an `sgen` in both cases | Online row retains its `gen` or `ext_grid` role and its own voltage setpoint |
| Row order is reversed so the online unit appears first | Both role checks pass | Both orders preserve source-row bus/status and yield the same solved voltages and line flows |
| Clean two-bus result | Accepted | Accepted |
| Add 1 MW to the reported slack-generator active power | Accepted | Rejected |
| Add 1 Mvar to generator reactive power or 1 MW to sending-end branch active power, separately | Both rejected | Both rejected |

## Reproduce

Run these commands with Git and Python 3.12 in a new directory and an active virtual environment. Place the ZIP in that directory. Each patch modifies the local pandapower checkout.

```sh
python -m zipfile -e PowerGrid_Converter_Regression_Kit.zip kit
git clone https://github.com/e2nIEE/pandapower.git pandapower
git -C pandapower checkout --detach 9860f086ccfa9b3a578b5a7c5c6a536e832fa183
python -m pip install -e ./pandapower
python kit/check_regressions.py stock pandapower
git -C pandapower apply --check ../kit/online-representative.patch ../kit/generator-active-power.patch
git -C pandapower apply ../kit/online-representative.patch ../kit/generator-active-power.patch
python kit/check_regressions.py patched pandapower
```

The stock runner succeeds only when the two offline-first role cases and the generator-active-power assertion fail for their expected reasons. All other controls must pass. After patching, all five test methods must pass. Each test file also runs directly with Python or pytest against an installed converter.

`test_native_roles.py` permutes co-located online and offline generator rows at both a PV bus and a reference bus. It checks source-row lookups, service flags and the online voltage target, then compares the two solved networks within an absolute tolerance of `1e-8`.

`test_generator_readings.py` prescribes both complex bus voltages on a lossless line. Ohm's law gives the current and complex power at each end, which fix the source generation and receiving load. The converted network solves from a flat start. Each modified reading is tested in isolation using the validator's default tolerances.

## Upstream converter tests

The two production patches above change only the converter. A separate test-data correction, `transformer-reference.diff`, updates the expected readings in upstream's existing nine-bus positive-susceptance test. That test changes transformer taps and charging, then recomputes reactive generation while retaining the original active generation. Both expected readings now come from its existing admittance matrix and solved bus voltages. All upstream assertions and tolerances are retained.

To run the complete upstream PPC import test module on the patched checkout:

```sh
git -C pandapower apply ../kit/transformer-reference.diff
python -m pip install pytest pytest-timeout PYPOWER==5.1.19
(cd pandapower && python -m pytest -q test/converter/test_from_ppc.py)
```

The converter patches include pandapower code under the BSD 3-Clause license in `PANDAPOWER_LICENSE.txt`. The kit's test and packaging code use the repository MIT license in `LICENSE`.
