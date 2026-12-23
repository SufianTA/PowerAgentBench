# Independent check of the hosted IEEE RTS24 basic power flow

The two platform exports match the source network. PowerGrid's local tap-normalized pandapower 3.5.6 result matches both hosted solutions. The default local converter produces a materially different state on the same AC fields. In this case the evidence supports a local converter correction. The hosted outputs already satisfy the source equations.

| Compared with hosted pandapower | Largest voltage magnitude difference | Largest terminal P difference | Largest terminal Q difference |
| --- | ---: | ---: | ---: |
| Default local pandapower 3.5.6 | 0.03853675 pu | 2.058904 MW | 22.511076 MVAr |
| Local pandapower 3.5.6 with tap correction alone | 6.67e-16 pu | 1.51e-12 MW | 5.05e-12 MVAr |
| Hosted MATPOWER | 6.67e-16 pu | 9.38e-13 MW | 2.09e-12 MVAr |

At bus 9 the raw local voltage was 0.96279794 pu and the hosted voltage was 1.00133469 pu. The largest terminal error was the reactive injection from bus 7 on line 7→8: 49.35068384 MVAr locally versus 26.83960738 MVAr hosted. This is the downstream consequence of the changed voltage state. The separate fixed-phasor study localized the underlying two-port discrepancy to five transformer rows. For the other hosted comparator, MATPOWER, tap-normalized local output differed by at most 4.45e-16 pu in voltage magnitude and 3.48e-12 MVAr in branch reactive power.

## Matching and independent reconstruction

- The checker verifies the public MATPOWER 8.1 input's exact SHA-256 and compares 24×13 bus, 33×10 generator, 38×13 branch fields and baseMVA directly against the archived PYPOWER network. It verifies that the private archive declares the basic profile, the two solver families, their verified status and the expected units. [Public MATPOWER source](https://github.com/MATPOWER/matpower/blob/8.1/data/case24_ieee_rts.m).
- For each export it joins buses by external ID and branches by directed endpoint labels including parallel suffixes. It matches all 38 rows. The four parallel endpoint groups have identical source electrical rows; counts and reported flows can be compared without claiming physical asset identity. For generation, only the bus identity and online row count are used; the checker sums native P/Q by bus. The output covers all 33 online units.
- Evaluating source two-port admittances on each hosted solver's own phasors gives maximum terminal P/Q component residuals of **1.48e-14 pu** for MATPOWER and **1.60e-14 pu** for pandapower. Independently summing terminals, bus shunts, load and reported generation gives maximum nodal component residuals of **2.31e-12 pu** for both on the 100 MVA base. These are maxima of absolute P and Q components. They are distinct from differences between two separately solved states.
- The direct comparisons use the hosted solver family labels. The code does not assume the platform uses either locally pinned release or establish how the hosted converter works. Only the basic profile and this network were submitted. The platform evaluated its own solvers; the PowerGrid normalization ran locally.

## Reproduce

Run the following from this directory with the official uploaded MATPOWER case and an authorized private hosted result archive. The ordinary Python standard library is sufficient.

```bash
python compare_hosted_rts.py case24_ieee_rts.m private-result.zip \
  ../upstream/native-receipts.zip ../upstream/diagnostic-receipts.zip source_residuals.json
```

The [sanitized measurements](source_residuals.json) include per-bus and per-branch residuals, physical-unit maxima, and the terminal identity, side and signed difference of each comparison's largest residual. The [checker](compare_hosted_rts.py) outputs only derived data. The native trial, intervention sources, host-independent reproduction and fixed-phasor diagnosis remain public in the [upstream directory](../upstream/).
