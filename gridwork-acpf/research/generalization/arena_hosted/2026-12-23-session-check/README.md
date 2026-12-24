# PowerArena follow-up, December 23, 2026 (Pacific)

The public custom runner loaded after the previously advertised 00:00 UTC reset. It offered MATPOWER and pandapower, Basic and With reactive limits. The available browser had no open prior PowerArena job, and the upload page showed neither the original guest's run history nor its remaining allowance. The earlier workstation was unavailable. Continuity with the guest that received the five-file quota response could not be established. Zero files were submitted in this follow-up.

| Registered input | Requested profile | Hosted outcome in this follow-up |
|---|---|---|
| ref_offline_first.m and ref_online_first.m | Basic | Neither submitted. The earlier offline-first quota rejection remains the only recorded hosted REF attempt. |
| q30_ab.m and q30_ba.m | With reactive limits | Profile visible. Both unsubmitted. The published 1.0316407745 pu and 5/40 MVAr values are offline expectations. |
| rts73_redispatched.m, original order | With reactive limits | Unsubmitted. Remaining slots for the original guest unknown. |

The [earlier ledger](../ledger.json) contains two completed PV jobs. It contains no completed reference-bus pair. No new result bundles, solver verdicts, bus identities, angles, terminal flows or per-generator measurements were available to compare. No inference about solver agreement follows from these missing results.

From this directory in a checkout of the contributor branch, run `python verify_inputs.py` to check the five registered source-file hashes and the identities of the earlier completed jobs. This verifies inputs and archived coverage only. [Registered Q-limit protocol](https://github.com/SufianTA/PowerAgentBench/blob/922ad05712764fd38b91693e32a56ffc3158501a/gridwork-acpf/research/continued/powerio/PROTOCOL.md) · [RTS-73 source release](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-rts73-dispatch-study-v1.0.0)
