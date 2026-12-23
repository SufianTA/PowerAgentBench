# Same electrical inputs through PowerIO and the direct importer

Sixteen matched cases used PowerIO 0.12.5 to parse the original MATPOWER literal files, serialize and reload PowerIO's representation, emit native pandapower JSON and run pandapower 3.5.6. Sixteen direct-import comparisons used the exact same pandapower distribution. All 32 numerical runs converged. Independent native MATPOWER 8.1 results bind to the exact source bytes.

| Conversion route | Profile | Bus voltage, angle, branch ends and bus Q | Source-machine P and Q |
|---|---|---:|---:|
| Direct from_ppc, 3.5.6 | Basic | 8/8 | 0/8 |
| Direct from_ppc, 3.5.6 | Enforced Q limits | 2/8 | 0/8 |
| PowerIO to pandapower 3.5.6 | Basic | 8/8 | 8/8 |
| PowerIO to pandapower 3.5.6 | Enforced Q limits | 8/8 | 8/8 |

The PowerIO route emitted two regulating native generators at bus 2. Source identities were verified from the original distinct 15 and 25 MW schedules at that bus. With limits enforced on the +30 MVAr case, both row orders maintained the aggregate bound and assigned 5 and 40 MVAr to the respective machines. The earlier 1.1.0 hosted results concern different, offline-first fixtures. This table tests the documented software route offline; a hosted result needs its own service output. The equivalent driver also agrees in these cases. This comparison establishes no accuracy advantage over the existing PowerIO route on this panel.

The per-machine endpoint uses the declared MATPOWER range-weighted allocation convention; the physical bus balance alone cannot identify a unique sharing rule. Source-unit meters, dispatch targets, OPF and operational control are different questions.

Run `python gridwork-acpf/research/continued/powerio/verify_route.py` from the tagged repository to recompute the four counts from the full raw observations. The two literal +30 MVAr files in `fixtures/` are the prospectively selected hosted inputs. In the public uploader choose the profile that enforces reactive limits if offered. Basic results belong to a separate comparison.

[Protocol and hosted pair selection](https://github.com/SufianTA/PowerAgentBench/commit/922ad05712764fd38b91693e32a56ffc3158501a) · [Native execution](https://github.com/SufianTA/PowerAgentBench/actions/runs/51449676363) · [Full numerical results](native.json) · [Source relation to earlier hosted experiments](../../generalization/arena_hosted/README.md)
