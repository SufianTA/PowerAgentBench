# AC power flow with co-located voltage-regulating generators

Two available machines may share the same voltage target but supply different reactive ranges. Importing only the first as a regulator can convert the second machine to a fixed injection. The equivalent driver compacts co-located common-target PV machines to a single regulating row with summed P and Q capability and returns source-row-ordered outputs. Its reported unit-level reactive allocation follows the finite-range MATPOWER convention. Metered machine dispatch requires separate evidence.

## Run the example

Extract `PowerGrid_PV_Capability_Kit.zip` into an empty directory. In a Python 3.12 virtual environment:

```sh
python -m pip install "pandapower @ git+https://github.com/e2nIEE/pandapower.git@9860f086ccfa9b3a578b5a7c5c6a536e832fa183"
python -m unittest discover -v
python pv_groups.py example.json --limits > limited-result.json
python pv_groups.py example.json > basic-result.json
```

The example has two buses and a 30 MVAr load at bus 2. With limits enabled the machines supply 5 and 40 MVAr, and bus 2 reaches **1.0316407745 pu**. With limits disabled the bus remains at **1.04 pu**. The JSON receipt includes source and equivalent-case digests, converter digest and version, source-aligned voltage angles, both branch ends, native equivalent-machine readings and reconstructed source-unit readings. Branch power columns in `branch_from_mva` and `branch_to_mva` are [MW, MVAr], oriented from the original from/to buses respectively. Each allocation is labeled by its origin.

In a tagged full repository checkout the script reuses the existing projection from the earlier engineering study; install PYPOWER==5.1.19 alongside pandapower for that import. The portable kit contains the exact two projection functions it needs and avoids this extra dependency.

## Scope

Input is balanced, single-reference, fixed-dispatch MATPOWER v2 **JSON** with bus, branch and gen matrices. Generator rows retain original identities in the receipt. The calculation uses local common voltage targets, finite rectangular reactive ranges, fixed taps, a flat start and up to 50 Newton iterations. PQ generators keep their input character. Offline rows contribute zero. Unknown case extensions, conflicting PV targets, regulated buses without online generation, capability curves, dispatchable loads and multiple online reference units are outside the interface. A slack reactive limit requiring reference reassignment produces an explicit error. Network, solver and numerical failures remain possible. Limits disabled can yield allocations outside individual ranges, as in ordinary unconstrained power flow. OPF, dynamic controls and utility dispatch are separate problems.

## Measured two-bus evidence

The registered study permuted two units across four reactive loads, four positive/negative limit conditions across the two profiles, and two conversion arms. Its 32 pandapower solves were paired by exact input digest with 16 independent native MATPOWER solves. In the basic profile stock conversion agreed with the bus/terminal reference for **8/8** but with the source-unit Q allocation for **0/8**. With limits enforced it agreed at network level for **2/8** and at unit level for **0/8**. The equivalent agreed at both levels for **16/16**. Across all equivalent results the largest terminal-component difference against native MATPOWER was below 2.0e-13 MW/MVAr. The cases share one constructed topology. These figures measure its defined behaviors, not operational prevalence.

[Preregistered protocol](https://github.com/SufianTA/PowerAgentBench/blob/4f7f492083f36a9a7fc76290df53facd330e6ff3/gridwork-acpf/research/continued/aggregate/PROTOCOL.md) · [Native converter matrix](https://github.com/SufianTA/PowerAgentBench/actions/runs/51448625869) · [Independent MATPOWER measurements](https://github.com/SufianTA/PowerAgentBench/tree/f3a4209302a66882f6aeeb995ab060467a01d98b/gridwork-acpf/research/continued/reference)
