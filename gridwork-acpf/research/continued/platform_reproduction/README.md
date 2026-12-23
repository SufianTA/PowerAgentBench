# Running the released PV capability kit on Windows and Linux

Two clean hosted runners downloaded the public v1.2.0 ZIP, installed the pinned pandapower commit with the README's pip command, executed the five packaged tests and ran both example CLI profiles. Every command exited successfully. The only checked-out project code used was the external comparison harness. Both the numerical program and the native MATPOWER reference came from published release assets.

[Download the tested ZIP](https://github.com/SufianTA/PowerAgentBench/releases/download/powergrid-reactive-capability-v1.2.0/PowerGrid_PV_Capability_Kit.zip) · [Native release-consumer CI](https://github.com/SufianTA/PowerAgentBench/actions/runs/51453205511) · [Comparison harness](reproduce.py)

| Environment | Python | Hosted image version | Outcome |
|---|---|---|---|
| Windows Server 2025 x64 | 3.12.10 | win25-vs2026, 20261213.340.1 | Fresh installation, all five tests, both profiles passed |
| Ubuntu 24.04 x86_64 | 3.12.16 | ubuntu24, 20261129.29.1 | Fresh installation, all five tests, both profiles passed |

Both installations reported pandapower 4.0.0 at the requested development commit, NumPy 2.4.6, SciPy 1.18.1 and pandas 3.0.6. The receipts include the platform, VCS provenance, actual converter digest and command exit codes. These are observations on the two named clean runner images.

## Try it on Windows

Place the downloaded ZIP in a new directory, open PowerShell there, and use Git and Python 3.12. These commands use the virtual environment's interpreter explicitly.

```powershell
py -3.12 -m zipfile -e PowerGrid_PV_Capability_Kit.zip kit
py -3.12 -m venv venv
Set-Location kit
..\venv\Scripts\python.exe -m pip install "pandapower @ git+https://github.com/e2nIEE/pandapower.git@9860f086ccfa9b3a578b5a7c5c6a536e832fa183"
..\venv\Scripts\python.exe -m unittest discover -v
..\venv\Scripts\python.exe pv_groups.py example.json --limits
..\venv\Scripts\python.exe pv_groups.py example.json
```

CI used Python's standard URL and ZIP readers, created a new virtual environment with `python -m venv`, and ran the same pip, unittest and driver argument lists with its environment interpreter. It captured each driver's original stdout as JSON. The release ZIP digest was `68b3f50ec50eedbe52dba6cb6e414c92582218505c579adc4bda5c40f4472cab`. The exact eight-member roster and all seven file hashes in its internal manifest were checked. The native evidence ZIP digest was `b368b11f01807e9b4bff89c1853e38af3d0a470e3717a572e405d642435ed4b4`.

## Scientific and source-identity check

We matched the JSON example to the MATPOWER case as arrays, including the original generator row order, branch orientation, base MVA and version. We verified the literal MATPOWER file digest against each archived reference. Both operating systems yielded identical reported scientific values for the measured quantities below.

| Example profile | Bus 2 voltage | Source row 2 Q | Source row 3 Q | Largest branch terminal difference vs native MATPOWER |
|---|---:|---:|---:|---:|
| Basic | 1.0400000000 pu | 5.3963936192 MVAr | 43.1711489534 MVAr | 1.954e-13 MW/MVAr |
| Reactive limits | 1.0316407745 pu | 5.0000000000 MVAr | 40.0000000000 MVAr | 0 MW/MVAr |

The checker compared all bus magnitudes and angles, active/reactive power at both oriented circuit ends, and active/reactive readings on all three original generator rows. The largest source-generator Q gap was 1.919e-13 MVAr across the two profiles. The source maps retained generator rows 1, 2, 3 on buses 1, 2, 2 and mapped them to equivalent rows 1, 2, 2. Row 1 was a native measurement. Rows 2 and 3 retained scheduled active power and an explicitly labeled allocation of reactive power.

[Windows measurement and environment](windows.json) · [Ubuntu measurement and environment](ubuntu.json) · [Original native MATPOWER run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51448343936)
