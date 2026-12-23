# A three-bus radial export with a known terminal-power error

A 50 MVA synthetic MATPOWER case connects buses 81, 24 and 57 in series. Bus 81 supplies two PQ loads. The two exports contain the same original source reference, phasors, generation and synthetic archived status. The changed export adds 1.75 MVAr to one receiving-end flow. These files model the PowerArena export contract and use no platform service, external solver or field data.

| Archive | Source verdict | CLI exit | Largest terminal discrepancy |
| --- | --- | ---: | ---: |
| [clean.zip](inputs/clean.zip) | accepted | 0 | 4.88 × 10⁻¹² pu |
| [changed.zip](inputs/changed.zip) | inconsistent | 2 | 0.0350000000013 pu |

The source reviewer located the changed value at the receiving end of branch 2, from bus 24 to bus 57. The archive reports −2.6474865625 MVAr, while the rectangular-voltage calculation gives −4.3974865625 MVAr. On the 50 MVA base, the difference is exactly 0.035 pu before serialization. The largest scheduled-injection residual in both reviews was 3.30 × 10⁻¹² pu. The default CLI tolerance was 10⁻⁶ pu. [Original source](inputs/radial3.m) · [Expected values](oracle.json) · [Measured clean receipt](measured-clean.json) · [Measured changed receipt](measured-changed.json)

## Reproduce the measurements

From this example directory, pass the path to the portable distribution’s `review-export.py`. The verification script uses Python 3.10 or later and the standard library. It regenerates all three inputs in a temporary directory, checks them byte for byte, invokes the reviewer on each archive, and compares its exit status, decision and changed terminal witness with the precomputed oracle.

```sh
python verify.py /path/to/review-export.py
```

In the source repository, the corresponding command from this directory is `python verify.py ../../arena_bridge/bridge.py`. To work with a new set of inputs directly, run the following commands. The final command exits with status 2 for the expected inconsistency.

```sh
python generate.py new-inputs
python /path/to/review-export.py new-inputs/clean.zip new-inputs/radial3.m
python /path/to/review-export.py new-inputs/changed.zip new-inputs/radial3.m
```

## Calculation

The generator chooses rectangular bus voltages and derives source demand and generation from currents. For each line directed from bus $f$ to bus $t$, the series current is $I=(V_f-V_t)/Z$. With total shunt susceptance $b$, the two currents directed into the line are $I_f=I+j b V_f/2$ and $I_t=-I+j b V_t/2$. At each terminal $S=50V\overline{I_{\mathrm{terminal}}}$ in MVA. At each load bus the demand equals the negative sum of its incident terminal powers.

| Bus | Rectangular voltage (pu) | Real power injection (MW) | Reactive power injection (MVAr) |
| ---: | --- | ---: | ---: |
| 81 | 1.020 + j0 | 36.2100 | 8.2018200000 |
| 24 | 0.999 − j0.025 | −19.1734 | −3.9802523250 |
| 57 | 0.986 − j0.039 | −16.3576 | −4.3974865625 |

The two series impedances are 0.020 + j0.040 pu and 0.025 + j0.050 pu. Their total charging susceptances are 0.018 and 0.0125 pu. The CSV exports round polar voltages to 12 decimal places and list branch rows in reverse source order. The generator uses its own complex-current equations and imports only Python standard library modules. All fixture code and data use the repository’s MIT license.
