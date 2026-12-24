# Restore a proposed original-project commit

The six mail patches in this directory are independent commits against their respective original projects. Each includes the production change and its native tests, or the worked example for PowerSkills. Each pandapower patch starts directly on the same original develop commit. The [manifest](manifest.json) supplies repository, base commit, topic name, original prepared commit and expected complete Git tree. The first three review candidates already have branches on the PowerAgentBench, PowerMCP and PowerWF forks. This directory supplies the remaining six candidates as portable sources on the study fork.

Starting in a clean checkout of the corresponding original repository, create a local branch at the recorded base and apply one downloaded patch. For example, with the PowerIO patch at `../powerio.patch`:

```sh
git switch -c fix/transformer-shunt-terminal-ownership 33533b1b697b36e6d905f1d9324c9fe2bb6a4b89
git am ../powerio.patch
git rev-parse 'HEAD^{tree}'
```

The expected tree for this example is `63fcc9ae9d7eb70c47d84d3d2d6dd867437624ac`. Git can assign a new commit ID on import because committer identity and commit time are local. The full tree ID verifies the source and tests. The [fork workflow](../../.github/workflows/decision-restore-pr-sources.yml) restores every candidate into the original repository at its exact base and compares the entire resulting tree.

| Source | Original project | Patch |
|---|---|---|
| `fix/from-ppc-online-regulator` | e2nIEE/pandapower | [pandapower-01.patch](pandapower-01.patch) |
| `fix/from-ppc-measured-generation` | e2nIEE/pandapower | [pandapower-02.patch](pandapower-02.patch) |
| `fix/from-ppc-validation-units` | e2nIEE/pandapower | [pandapower-03.patch](pandapower-03.patch) |
| `fix/from-ppc-branch-service` | e2nIEE/pandapower | [pandapower-04.patch](pandapower-04.patch) |
| `feat/paired-outage-line-playbook` | Power-Agent/PowerSkills | [powerskills.patch](powerskills.patch) |
| `fix/transformer-shunt-terminal-ownership` | eigenergy/powerio | [powerio.patch](powerio.patch) |

[Approval scope and dependencies](../APPROVAL.md)
