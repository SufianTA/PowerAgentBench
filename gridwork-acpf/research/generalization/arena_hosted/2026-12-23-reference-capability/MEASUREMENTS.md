# Five hosted PowerArena cases, December 23, 2026 (Pacific)

PowerArena admitted five custom files in the same guest session. MATPOWER 8.1 and pandapower 3.5.6 received a hosted `verified` verdict for all five. All reports identify PowerIO 0.12.5. The five result archives were generated between 05:31:02 and 05:34:23 UTC on December 24. Each archive passed checks on its registered input SHA-256, byte length, report source SHA-256 and actual profile. The [sanitized ledger](ledger.json) retains each archive digest and every solver bus, oriented branch-end P/Q and generator P/Q measurement. It contains no guest links. The earlier quota rejection and missing-session attempt retain their original dates.

| Uploaded case | Hosted profile | Native iterations, MATPOWER / pandapower | Measured result |
|---|---|---:|---|
| ref_offline_first | Basic | 3 / 3 | Offline reference-bus unit supplied 0 MW and 0 MVAr. Online reference unit supplied 45.68298319 MW and −4.97526182 MVAr. |
| ref_online_first | Basic | 3 / 3 | Exactly the same source-aligned machine values, bus voltages and oriented terminal powers within each engine after swapping the two source rows. |
| q30_ab | With reactive limits | 7 / 3 | Both engines reported A = 5 and B = 40 MVAr, with the expected fixed 15/25 MW active schedule. |
| q30_ba | With reactive limits | 7 / 3 | Both engines reproduced those readings on the corresponding permuted units. |
| rts73_redispatched | With reactive limits | 0 / 0 | Both engines matched the independently checked AC OPF witness electrically. The input already contains solved voltages. |

## Where generator row order mattered

On the three-bus reference fixture, row order produced zero change to every measured and source-aligned quantity in each engine. Between engines, the largest terminal gap was 2.274e−13 MW/MVAr and the largest individual Q gap was 4.477e−13 MVAr. The largest wrapped phase difference was 8.882e−16 degrees. Independent reconstruction from the source branches and phasors gave a maximum nodal imbalance of 5.857e−9 MW/MVAr across the four solves. Every offline-unit output was zero.

For both 30-MVAr-demand source orders, MATPOWER reported bus 2 at **1.0316407745160139 pu** and pandapower at **1.0316407745153529 pu**. All four runs passed the predeclared voltage, angle, terminal-power and unit-Q criteria. Both engines supplied **45 MVAr in total**, split 5/40 across A/B. The exported source-oriented branch powers (P, Q at the sending end, then P, Q at the receiving end) were approximately **−40 MW, −10.7130750571 MVAr, +40 MW, +15 MVAr**. The largest terminal discrepancy from the independent MATPOWER reference was 2.748e−10 MW/MVAr. The initial checker withheld attribution because the hosted single bus-1 machine was labeled `bus-1-2`. The extended mapping accepts that exact spelling for the unique slack of this fixed input; unknown IDs continue to abstain. Each bus-2 identity was also checked against its distinct scheduled P. [Registered Q-limit protocol](https://github.com/SufianTA/PowerAgentBench/blob/922ad05712764fd38b91693e32a56ffc3158501a/gridwork-acpf/research/continued/powerio/PROTOCOL.md)

## Redispatched 73-bus case

The preceding two-bus experiment puts both machines at their upper Q limits. It establishes behavior at saturation. Sharing between units while both have unused capacity remains untested in that hosted pair.

The supplied original-order RTS-73 case initializes at the known feasible state. Both engines returned in zero iterations. The checks covered 73 buses, all 120 source-oriented branches and total P/Q from 99 online units. Each engine agreed electrically with both the OPF witness and independent limited-profile native MATPOWER PF at the declared tolerances. Against OPF, the largest terminal difference across both engines was 3.198e−12 MW/MVAr. Against native limited PF it was 9.356e−8 MW/MVAr. This measures reproduction of a solved state on the hosted platform. The [previous cold-start test](../../../continued/redispatch_control/cold_start/README.md) ran separately.

| Engine | Measured bus-123 Q total (MVAr) | Feasible source-row-33 Q at that total (MVAr) | Compatible row-33 Q if fixed PG is preserved (MVAr) |
|---|---:|---:|---:|
| MATPOWER | 24.794627407096328 | [−25, 124.794627407096328] | 35.2622064281422 |
| pandapower | 24.794627407096056 | [−25, 124.794627407096056] | 35.26220642814209 |

The interval for each engine uses its own measured total and the original generator limits. The hosted names identify three machines at bus 123 without independently authenticating their original source-row numbers. The last column enumerates assignments preserving each non-reference machine’s scheduled MW within 1e−6 pu. In each engine two assignments fit and both give the same candidate for row 33. Native OPF assigned 31.9200830447 MVAr there and native PF assigned 35.2622064249 MVAr. The measured terminal and bus-level agreement is independent of assigning that last row label. [Full RTS comparisons and measured labels](rts73-measured.json)

## Reproduce from public measurements

Run from this directory:

```sh
python check.py ledger.json
python rts73.py ledger.json ../../../continued/redispatch_control/evidence.json.gz
python -m unittest discover -v
```

The original private ZIPs were separately re-extracted and compared to every archived numeric table and digest. Holders of all five raw ZIPs can repeat that byte-level check with `python check.py ledger.json --archives` followed by their local filenames. Five admitted files used the previously reported five-file daily allowance. The exact remaining counter was not reported by the downloadable archives. This dataset covers these five source files, two installed engines and their named profiles.
