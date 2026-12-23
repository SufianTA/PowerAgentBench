"""Probe the native validator on analytically prescribed readings and isolated edits."""

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import pandapower as pp
from pandapower.converter.pypower.from_ppc import from_ppc, validate_from_ppc

LIMITS = {"bus_vm_pu": 1e-6, "bus_va_degree": 1e-5, "branch_p_mw": 1e-6,
          "branch_q_mvar": 1e-6, "gen_p_mw": 1e-6, "gen_q_mvar": 1e-6}
# (quantity keys) and (observed table cells) are deliberately independent here.
# p0/q0 etc. name original generator rows, f/t are the two original line terminals.
CASES = [
    ("clean", (), {}),
    ("one_unit_p", (("p0", 1),), {}),
    ("same_bus_opposed_p", (("p0", 1), ("p1", -1)), {}),
    ("same_bus_opposed_q", (("q0", 1), ("q1", -1)), {}),
    ("distinct_bus_opposed_q", (("q0", 1), ("q3", -1)), {}),
    ("single_offline_q", (("q2", 1),), {}),
    ("angle_inside_default", (("va", 3e-6),), {}),
    ("angle_outside_default", (("va", 3e-5),), {}),
    ("vm_inside_custom", (("vm", 3e-4),), {"bus_vm_pu": 1e-3}),
    ("vm_outside_custom", (("vm", 3e-3),), {"bus_vm_pu": 1e-3}),
    ("disabled_angle", (("va", 0.01),), {"bus_va_degree": None}),
    ("disabled_magnitude", (("vm", 0.01),), {"bus_vm_pu": None}),
]
for end in ("f", "t"):
    for key, companion in (("p", "q"), ("q", "p")):
        field = "branch_" + key + ("_mw" if key == "p" else "_mvar")
        cases = [
            ("inside", 0.003, 0.01),
            ("outside", 0.03, 0.01),
            ("disabled", 1.0, None),
        ]
        for test, delta, limit in cases:
            CASES.append((f"branch_{end}_{key}_{test}", ((end + key, delta),), {field: limit}))


def analytic(case_file):
    spec = importlib.util.spec_from_file_location("kit_readings", case_file)
    kit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kit)
    source = kit.solved_case()
    # Preserve the aggregate slack injection. The colocated static unit is 4 MW, 3 Mvar.
    gens = source["gen"][0]
    static = gens.copy()
    static[1:3] = [4, 3]
    offline = static.copy()
    offline[7] = 0
    offline[1:3] = 0
    pq = static.copy()
    pq[0:3] = [2, 2, 1]
    source["gen"] = np.vstack([gens.copy(), static, offline, pq])
    source["gen"][0, 1:3] -= static[1:3]
    source["bus"][1, 2:4] += pq[1:3]
    return source


def evaluate(source, net):
    bus_id = int(source["bus"][1, 0])
    line_index, = net.res_line.index
    targets = {"va": ("res_bus", bus_id, "va_degree"), "vm": ("res_bus", bus_id, "vm_pu")}
    for end, full_end in (("f", "from"), ("t", "to")):
        for key, units in (("p", "mw"), ("q", "mvar")):
            targets[end + key] = ("res_line", line_index, f"{key}_{full_end}_{units}")
    rows = []
    for src, lookup in net._from_ppc_lookups["gen"].iterrows():
        kind, idx = str(lookup.element_type), int(lookup.element)
        native = net[kind].loc[idx]
        assert int(native.bus) == int(source["gen"][src, 0])
        assert bool(native.in_service) == bool(source["gen"][src, 7])
        for key, field in (("p", "p_mw"), ("q", "q_mvar")):
            targets[key + str(src)] = ("res_" + kind, idx, field)
        rows.append({"source_row_0based": int(src), "bus": int(native.bus), "kind": kind,
                     "index": idx, "online": bool(native.in_service)})
    assert [r["kind"] for r in rows] == ["ext_grid", "sgen", "sgen", "sgen"]
    checks = []
    for name, edits, override in CASES:
        bounds = dict(LIMITS, **override)
        restore = []
        try:
            for key, delta in edits:
                table, idx, field = targets[key]
                df = net[table]
                original = df.at[idx, field]
                restore.append((df, idx, field, original))
                df.at[idx, field] = original + delta
            # The independent contract is scalar P per unit, Q summed within each
            # source bus, and independent physical units for each bus/branch column.
            expected = {"bus_vm_pu": 0., "bus_va_degree": 0., "branch_p_mw": 0.,
                        "branch_q_mvar": 0., "gen_p_mw": 0., "gen_q_mvar": 0.}
            q_by_bus = {}
            names = {"vm": "bus_vm_pu", "va": "bus_va_degree", "fp": "branch_p_mw",
                     "tp": "branch_p_mw", "fq": "branch_q_mvar", "tq": "branch_q_mvar"}
            for key, delta in edits:
                if key in names:
                    expected[names[key]] = max(expected[names[key]], abs(delta))
                elif key[0] == "p":
                    expected["gen_p_mw"] = max(expected["gen_p_mw"], abs(delta))
                else:
                    bus = rows[int(key[1:])]["bus"]
                    q_by_bus[bus] = q_by_bus.get(bus, 0) + delta
            expected["gen_q_mvar"] = max(map(abs, q_by_bus.values()), default=0)
            oracle = all(bounds[k] is None or error < bounds[k] for k, error in expected.items())
            decision = bool(validate_from_ppc(source, net, max_diff_values=bounds))
            checks.append({"name": name, "edits": dict(edits), "overrides": override,
                           "predicted_max_deltas": expected, "expected_accept": oracle, "native_accept": decision})
        finally:
            for df, idx, field, original in restore:
                df.at[idx, field] = original
        assert validate_from_ppc(source, net), "clean restoration failed"
    return rows, checks


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm", choices=("stock", "released", "quantity"))
    p.add_argument("kit", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    source = analytic(args.kit / "test_generator_readings.py")
    net = from_ppc(copy.deepcopy(source), f_hz=60, validate_conversion=False)
    pp.runpp(net, init="flat", calculate_voltage_angles=True, tolerance_mva=1e-10,
             numba=False, lightsim2grid=False)
    assert net.converged
    roles, rows = evaluate(source, net)
    fingerprint = hashlib.sha256(Path(validate_from_ppc.__code__.co_filename).read_bytes()).hexdigest()
    receipt = {"arm": args.arm, "upstream": os.environ["UPSTREAM"], "runner": os.environ["GITHUB_SHA"],
               "run_id": os.environ["GITHUB_RUN_ID"], "source_sha256": fingerprint,
               "clean_vm": net.res_bus.vm_pu.tolist(), "roles": roles, "checks": rows}
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    expected_names = set()
    if args.arm != "quantity":
        expected_names = {"angle_inside_default", "vm_inside_custom", "disabled_angle", "disabled_magnitude"}
        expected_names.update(name for name, *_ in CASES if name.startswith("branch_") and
                              (name.endswith("_inside") or name.endswith("_disabled")))
    if args.arm == "stock":
        expected_names.update(("one_unit_p", "same_bus_opposed_p"))
    mismatched = {r["name"] for r in rows if r["expected_accept"] != r["native_accept"]}
    print("Unexpected decisions against the declared per-quantity comparator:", sorted(mismatched))
    assert mismatched == expected_names, (mismatched, expected_names)


if __name__ == "__main__":
    main()
