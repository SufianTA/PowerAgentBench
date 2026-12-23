# PowerArena adapter-maintainer intake

Run from a checkout of this repository:

```bash
python gridwork-acpf/research/lab_program/contribution/rts24.py
```

The standard-library command regrades two archived native pandapower 3.5.6 outputs using the released reviewer. Success requires detecting the known wrong circuit and admitting the corrected one. For your adapter, append `--candidate your-aligned-state.json`. A different valid root might pass the source equations while differing from this particular archived basic-mode reference.

**Source and row contract.** Use the [portable MATPOWER fixture](../../adapter_revision_trial/upstream/case24_ieee_rts_trial.m) on its original 100 MVA base. Supply a raw [PowerGrid state](../../../regulation_audit/README.md) with bus identifiers, phasors, generation, and powers entering both terminals in original branch order. Buses are matched by ID. Retain the mapping when your adapter renumbers circuits or reverses a transformer. The command verifies the source digest.

**Expected values.** Bus 9 should be at 1.0013346909 pu within 1e-6 pu. At the sending end of source branch row 11, line 7→8, expect 26.83960738 MVAr within 0.001 MVAr. The full source decision must also be accepted. The old default conversion gave 0.96279794 pu and 49.35068384 MVAr. Its largest terminal discrepancy occurred on a different circuit from the five transformers with incorrect representations.

**Maintenance.** Record candidate commit, solver version, profile and mapping for each revision. Keep original requests with results. If the reference changes, publish a new version with the source and reason. The hosted PowerArena engines already agree here. This is a contribution for maintainer review on the PowerGrid fork.
