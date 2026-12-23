# PowerGrid converter conformance kit

Run three controlled native regressions on pandapower development revision `9860f086ccfa9b3a578b5a7c5c6a536e832fa183`. The first patch selects an online voltage-controlling generator while preserving source rows. The second compares observed generator active power against the reference. The third applies per-quantity tolerances independently in their physical units. Upstream BSD terms for patch excerpts are included.

## Reproduce from a clean checkout

Place this ZIP in an empty directory. In a Python 3.12 virtual environment with Git, use the following commands from that directory. Keep the extracted folder and upstream checkout as siblings.

```sh
python -m zipfile -e PowerGrid_Converter_Conformance_Kit.zip kit
git clone https://github.com/e2nIEE/pandapower.git upstream
git -C upstream checkout --detach 9860f086ccfa9b3a578b5a7c5c6a536e832fa183
python -m pip install -e ./upstream
python kit/run.py stock upstream --receipt stock.json
git -C upstream apply --check ../kit/online-representative.patch ../kit/generator-active-power.patch
git -C upstream apply ../kit/online-representative.patch ../kit/generator-active-power.patch
python kit/run.py released upstream --receipt released.json
git -C upstream apply --check ../kit/quantity-tolerances.patch
git -C upstream apply ../kit/quantity-tolerances.patch
python kit/run.py fixed upstream --receipt fixed.json
```

The original tests print expected failed assertions on stock. The enclosing runner returns success only when their specific messages and identities match. All five original test methods pass with the first two changes. The 24 extra conditions cover generator source rows, net reactive generation within a bus, opposite unit edits, enabled and disabled magnitude/angle tolerances, and P/Q at either line end. The stock stage expects 2 false acceptances and 12 false rejections; the released stage expects 12 false rejections; the fixed stage expects none. The three distinct JSON files record local measurements and the actual converter digest. A new run with the same receipt path preserves that existing file and returns an error.

Generator Q is compared by bus total. Transferring equal/opposite Q between co-located units should pass; transferring the same Q between different buses should fail. The offline-row and per-generator active-power tests check independent identities where relevant. The voltage test changes a reported angle by 0.000003 degrees, within the documented tolerance of 0.00001 degrees. The third change accepts it. A 0.00003-degree perturbation remains rejected.

## Broad upstream check

The three production diffs above change only the converter. To run its complete upstream import test module, apply the independent test-fixture diff after the three production diffs. The original nine-bus fixture changes a transformer while leaving an old expected active-generator reading; the test-data change recomputes both generator components from its own admittance matrix and voltages.

```sh
git -C upstream apply --check ../kit/transformer-reference.diff
git -C upstream apply ../kit/transformer-reference.diff
python -m pip install pytest pytest-timeout PYPOWER==5.1.19
(cd upstream && python -m pytest -q test/converter/test_from_ppc.py)
```

The source-based study and external precision controls are on the [contributor fork](https://github.com/SufianTA/PowerAgentBench/tree/gridwork-acpf-solver-v1/gridwork-acpf/research/continued/identity). This kit targets the pinned converter and the stated validation contract. The checks use small in-memory power-flow models; no utility data or external solver is required after installing pandapower.
