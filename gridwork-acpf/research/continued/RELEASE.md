# PowerGrid reactive capability 1.2.0

This contributor release delivers a source-mapped AC power-flow driver, verified converter repairs, eight small PowerArena input files and auditable numerical results. It fixes the previously published single-regulator experiment's scope: when several machines are actually available, choosing the first available row still can lose the rest of the plant's reactive capability.

In case30 and case118 an electrically equivalent generator split reversed the direct importer's comparison with MATPOWER under reactive limits. The four-arm original-file diagnosis also isolated a separate branch-status error that energized offline transformers. In an untouched Polish case, restoring branch status and generator role jointly brought all 3,504 branches' terminal powers within 5.64e-12 pu of native MATPOWER. The full seven-source primary comparison had zero complete outcomes; the repaired Polish and EPIGRIDS comparisons are targeted follow-ups. In the matched offline PowerIO route, both available generators regulated and all sixteen two-bus outputs agreed with the independent references.

| Asset | Use |
|---|---|
| PowerGrid_Reactive_Capability_Study.pdf | Four-page research note with controls, numerical outcomes, prior work and limitations |
| PowerGrid_PV_Capability_Kit.zip | Standalone native driver, source mapping, tests and worked case |
| PowerGrid_Converter_Repair_Kit.zip | Native upstream repair integration, instructions and component regressions |
| PowerGrid_Converter_Conformance_Kit.zip | Separately qualified three-patch comparison package |
| PowerArena_Reactive_Sharing_Cases.zip | Eight exact MATPOWER source files and the corresponding native numerical reference |
| PowerGrid_Capability_Evidence.zip | Protocols, source, measured ledgers, unavailable outcomes, machine/terminal states and receipt verifiers |
| SHA256SUMS.txt | Per-asset digests |

[Full research index and qualifications](https://github.com/SufianTA/PowerAgentBench/tree/powergrid-reactive-capability-v1.2.0/gridwork-acpf/research/continued) · [Public benchmark transfer](https://github.com/SufianTA/PowerAgentBench/actions/runs/51449339463) · [Original-file two-fault diagnosis](https://github.com/SufianTA/PowerAgentBench/actions/runs/51451023353) · [Fresh extracted driver test](https://github.com/SufianTA/PowerAgentBench/actions/runs/51449386992) · [Clean upstream converter tests](https://github.com/SufianTA/PowerAgentBench/actions/runs/51449864112)
