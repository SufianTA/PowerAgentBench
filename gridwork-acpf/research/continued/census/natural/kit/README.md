# PowerGrid converter repair kit

This kit exercises four production changes against one pinned pandapower development checkout. The patches preserve an available generator's voltage-control role, compare the measured generator active power, apply declared physical tolerances independently, and propagate source branch service status into transformer and impedance elements. The source-row and original measurement tests, quantity validator, first three patches and license files are copied unchanged from the qualified three-patch kit.

## Reproduce on a clean checkout

Use Git and Python 3.12 in an active virtual environment. Place **PowerGrid_Converter_Repair_Kit.zip** in a new directory and run the following commands there. Keep the extracted kit and checkout as siblings.

```sh
python -m zipfile -e PowerGrid_Converter_Repair_Kit.zip kit
git clone https://github.com/e2nIEE/pandapower.git upstream
git -C upstream checkout --detach 9860f086ccfa9b3a578b5a7c5c6a536e832fa183
python -m pip install -e ./upstream pytest pytest-timeout PYPOWER==5.1.19
python kit/run.py stock upstream --receipt stock.json
python kit/check_branch_service.py stock upstream --receipt branch-stock.json
git -C upstream apply --check ../kit/online-representative.patch ../kit/generator-active-power.patch
git -C upstream apply ../kit/online-representative.patch ../kit/generator-active-power.patch
python kit/run.py released upstream --receipt two.json
git -C upstream apply --check ../kit/quantity-tolerances.patch
git -C upstream apply ../kit/quantity-tolerances.patch
python kit/run.py fixed upstream --receipt three.json
python kit/check_branch_service.py stock upstream --receipt branch-three.json
git -C upstream apply --check ../kit/branch-status.patch
git -C upstream apply ../kit/branch-status.patch
python kit/run.py fixed upstream --receipt four.json
python kit/check_branch_service.py fixed upstream --receipt branch-four.json
git -C upstream apply --check ../kit/transformer-reference.diff
git -C upstream apply ../kit/transformer-reference.diff
(cd upstream && python -m pytest -q test/converter/test_from_ppc.py)
```

The stock runner deliberately reproduces the known mismatches and checks their identities. With the first two changes, all five original unit methods pass. With the third change, all 24 native validator decisions also agree with the study's oracle. The fourth change preserves those outcomes and makes a disabled transformer or impedance electrically equivalent to physical removal on the synthetic parallel-circuit controls. Branch tests cover lines, transformers and impedances, two source orders, and enabled, disabled and removed representations. The JSON files contain the exact converter digest and observations. Choose fresh receipt filenames for a repeat.

Only the final step applies the independent test-data correction. The upstream transformer fixture changes the model but retains an old generator active-power reading; the diff recomputes its reference readings using its original voltages and admittance matrix. The production changes need no fixture patch at runtime.

The detailed four-build comparison is separate from this combined checkout test. It measures the two original PGLib files that converged in the seven-file held-out trial. [Four-build results](https://github.com/SufianTA/PowerAgentBench/blob/3a8165034c7adc7ec524b71261e0ca8b27635288/gridwork-acpf/research/continued/census/natural/PROJECTION.md)
