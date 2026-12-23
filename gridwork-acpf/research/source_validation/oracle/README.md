# Independent multiport AC source conformance

The public PowerGrid adapter-review 1.1.0 CLI accepted all 120 admissible states and rejected all 1,664 inconsistent states in a manufactured-solution test on **24 synthetic sources**. For all **752** single branch-power mutations, the largest witness named the original row, correct terminal and P or Q. The five original phasor, slack, injection and terminal residual maxima appear in `results.json`. This trial found no new numerical false admission in the full reviewer.

| Reviewer method | Admissible accepted / 120 | Inconsistent rejected / 1,664 | Inconsistent accepted |
| --- | ---: | ---: | ---: |
| Converged flag | 120 | 0 | 1,664 |
| Voltage magnitudes against reference | 120 | 148 | 1,516 |
| Source physics without terminal exports | 120 | 840 | 824 |
| Full source physics | 120 | 1,664 | 0 |

All four methods produced zero indeterminate decisions on this supported finite sample. The 824 additional rejections from checking terminal exports comprise 752 individual terminal fields, 24 parallel-circuit swaps, 24 transformer-end swaps and 24 above-tolerance controls. Eight sources included a second independently anchored island. Each source contained one isolated bus. There were six basic cases and six reactive-limit cases in each of the target, upper-bound and lower-bound modes. The source sizes ranged from five to ten buses including the isolated bus. The 188 branch records included 24 offline circuits.

## How the reference is independent

Given a manufactured phasor vector, each series element contributes the complex matrix outer product `Cᴴ y C`. Here C maps bus voltages to the difference between the device-side terminal voltages. Charging and bus shunts contribute their own diagonal-admittance terms. With all elements assembled, multiply the dense nodal matrix by V and evaluate the complex bus power as `baseMVA × V × conj(Ybus V)` elementwise. Derive each device's two power exports separately at its physical ports. The maximum nodal-versus-port closure error was 8.66e−15 pu. The generator imports no solver, evaluator or product module. The external candidate is produced from these phasors and the independently computed injections.

The largest original generation reporting residual returned by the product was 7.92e−15 pu. A targeted source change at bus 3507 in seed 1211 increased both demand and reported generation by 1.98 MW. This preserved the nodal relation for the exported generation while violating the fixed generator's schedule. The single-state CLI exited 2 and named that bus and active-power schedule. Its corresponding reactive-power case also exited 2.

## Reproduce and inspect

The [protocol](PROTOCOL.md) was published at [2a7f85f](https://github.com/SufianTA/PowerAgentBench/commit/2a7f85fbba56c276a89776dc578eb31207eef66e). The generator and out-of-process harness were published through [c05187b](https://github.com/SufianTA/PowerAgentBench/commit/c05187bb1e7a93596b213d4b52623bd0de6f8a2d) before measurement. The release source is pinned at [5c67ff2](https://github.com/SufianTA/PowerAgentBench/commit/5c67ff28fa6d50cb85a8c4b139b3451515fc1a4a).

From the repository root with Python 3.12, use an unused output directory:

```sh
git worktree add --detach ../oracle-release 5c67ff28fa6d50cb85a8c4b139b3451515fc1a4a
python gridwork-acpf/research/source_validation/oracle/run.py \
  ../oracle-release/gridwork-acpf/adapter_review/review.py receipts
```

The program runs the actual `trial` subcommand separately for each seed and the `one` command for three selected cases. The [compressed CSV ledger](rows.csv.gz) contains the expected and observed labels, per-case and state input digests, four baseline decisions and branch-witness locations. [Machine-readable results](results.json) record per-source counts, batch digests, Git blob identities, and all discrepancies. The measured CSV has 1,784 data rows and SHA-256 `4a64f3a87cfd17807629592e22b01724bd69c1fe57716982d8351705bfdec2f2`. Platform math libraries can differ in low-order bits. Hosted checks compare classifications and localization across both the historical release and the branch execution.

This qualifies finite AC source-equation examples under the documented aggregate local-control contract. The generated conditions share a construction and correlated mutations. They supply coverage of mechanisms, without establishing deployment frequency, accuracy on arbitrary networks, stability or an external user outcome.
