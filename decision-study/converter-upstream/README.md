# Native pandapower converter review candidates

These patches apply to original [pandapower develop at 9860f086](https://github.com/e2nIEE/pandapower/tree/9860f086ccfa9b3a578b5a7c5c6a536e832fa183). Each includes an upstream pytest module. The measured-generator slice also corrects the stored reference calculation in an existing test after the transformer in that test is changed.

| Patch | What should fail on stock |
|---|---|
| `01-online-regulator.patch` | Both offline-first row orders tested across the PV and reference roles mistakenly select a static generator as the online voltage controller. |
| `02-measured-generation.patch` | A 1 MW corruption in measured active generation passes validation. The reactive corruption control is already rejected. |
| `03-validation-units.patch` | Six bus/terminal controls apply a threshold from a different quantity or end. The two generator controls pass on stock. |
| `04-branch-service.patch` | Four offline transformer/impedance and source-order controls incorrectly retain the device. Both line controls pass. See [the earlier transformer fix](https://github.com/e2nIEE/pandapower/pull/3147) and [original co-located generator discussion](https://github.com/e2nIEE/pandapower/issues/2685). |

Use Python 3.12 in a virtual environment. Each invocation modifies the supplied disposable checkout and requires a fresh receipt path. The program checks every patch against the original index, runs the newly added tests on stock, applies the selected production changes, and runs its new tests plus the entire upstream `test/converter/test_from_ppc.py` module. The original suite contains an expected failure. The XML-derived receipt names every collected test and marks its status.

```sh
git clone https://github.com/e2nIEE/pandapower.git native
git -C native checkout --detach 9860f086ccfa9b3a578b5a7c5c6a536e832fa183
python -m pip install -e ./native pytest pytest-timeout PYPOWER==5.1.19
python qualify.py native all receipt.json
```

For isolated runs use a clean checkout for each patch. Replace `all` by the filename stem. Fork CI repeats the four isolated builds and the combined build. This exercises the full from_ppc importer test module and the added model/validator controls. The rest of pandapower's package test suite and external simulators are outside that measured scope.

The [released numerical study](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-reactive-capability-v1.2.0) provides separate MATPOWER witnesses and held-out cases. The source-side license for pandapower patch excerpts is in `LICENSE-pandapower`.
