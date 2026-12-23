"""Post-outcome role profiles and replay agreement. Reads the frozen outcomes; changes no source."""
import json
import math
from pathlib import Path

import numpy as np

import run


def scientific_only(value):
    if isinstance(value, dict):
        return {k: scientific_only(v) for k, v in value.items()
                if k not in ("runner_commit", "wall_seconds")}
    if isinstance(value, list):
        return [scientific_only(v) for v in value]
    return value


def compare(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(compare(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(compare(x, y) for x, y in zip(a, b))
    if type(a) is float and type(b) is float:
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-10)
    return a == b


def case_profile(case_row, native, released):
    name = case_row["case"]
    case = json.loads(run.source_path(name).read_text())
    gen = case["gen"]
    buses = {int(r[0]): r for r in case["bus"]}
    group = {}
    for pos, row in enumerate(gen):
        group.setdefault(int(row[0]), []).append(pos)
    py_rows = {int(b): ids for b, ids in group.items() if buses[b][1] in (2, 3)}
    affected = {b: ids for b, ids in py_rows.items() if gen[ids[0]][7] <= 0 and
                any(gen[i][7] > 0 for i in ids[1:])}
    no_online = [b for b in buses if buses[b][1] == 2 and not any(gen[i][7] > 0 for i in group.get(b, []))]
    refs = [{"bus": b, "generators": len(group.get(b, [])), "online": sum(gen[i][7] > 0 for i in group.get(b, []))}
            for b in buses if buses[b][1] == 3]
    conflicts = [b for b, ids in py_rows.items() if len({gen[i][5] for i in ids if gen[i][7] > 0}) > 1]
    pq_gen = [b for b, ids in group.items() if buses[b][1] == 1 and any(gen[i][7] > 0 for i in ids)]
    flags = {"case": name, "ref_sources": refs, "pv_buses_without_online_gen": no_online,
             "regulated_buses_with_conflicting_online_vg": conflicts, "pq_buses_with_online_gen": pq_gen,
             "offline_first_online_later_regulated": sorted(affected)}
    mp_log = (run.OUT / (name + "-matpower.log")).read_text()
    flags["octave_errors"] = [line.strip() for line in mp_log.splitlines() if line.startswith("error:")
                              and not line.startswith("error: called from")]
    if name not in ("pglib_opf_case197_snem", "pglib_opf_case588_sdet", "pglib_opf_case793_goc"):
        return flags
    from transformer import prepare
    converted, _ = prepare(case)
    ppc = {**converted, **{k: np.asarray(converted[k], dtype=float) for k in native.FIELDS}}
    net = native.from_ppc(ppc, f_hz=60, validate_conversion=False)
    look = net._from_ppc_lookups["gen"]
    candidate = released.solve(run.source_path(name), source_start=True)
    audit = candidate["audit"]
    flags["candidate_audit"] = {k: audit[k] for k in ("decision", "reason", "failing_checks", "max_residuals") if k in audit}
    mstate = native.matpower_state(name, case)
    cstate = candidate["solution"]
    for field, value in (("vm_pu", np.asarray(cstate["vm_pu"])), ("terminals", native.terminal_array(cstate))):
        frozen = np.asarray(json.loads(run.state_path(name, "candidate").read_text())[field])
        if not np.allclose(value, frozen, atol=1e-12, rtol=0):
            raise ValueError("Repeated candidate drift: " + name)
    mp_vm = dict(zip(mstate["bus_ids"], mstate["vm_pu"]))
    pp_vm = dict(zip(cstate["bus_ids"], cstate["vm_pu"]))
    roles = []
    for b, ids in affected.items():
        members = []
        for i in ids:
            kind = str(look.loc[i, "element_type"])
            index = int(look.loc[i, "element"])
            members.append({"source_row": i+1, "online": bool(gen[i][7] > 0), "vg": gen[i][5],
                            "converted_kind": kind, "converted_online": bool(net[kind].at[index, "in_service"])})
        roles.append({"bus": b, "members": members, "matpower_vm": mp_vm[b], "candidate_vm": pp_vm[b],
                      "abs_vm_difference": abs(pp_vm[b] - mp_vm[b])})
    flags["native_roles_at_flagged_buses"] = roles
    positions = [b for b, row in buses.items() if row[1] in (2, 3) and any(gen[i][7] > 0 for i in group.get(b, []))]
    for key, vm in (("matpower", mp_vm), ("candidate", pp_vm)):
        deviations = []
        for b in positions:
            vg = {gen[i][5] for i in group[b] if gen[i][7] > 0}
            if len(vg) == 1 and abs(vm[b] - next(iter(vg))) > run.TOL:
                deviations.append({"bus": b, "abs_setpoint_error_pu": abs(vm[b] - next(iter(vg)))})
        flags[key + "_regulated_bus_voltage_deviations"] = deviations
    return flags


def main():
    native, released = run.import_release()
    frozen = json.loads((Path(__file__).parent / "ledger.json").read_text())
    rerun = json.loads((run.OUT / "ledger.json").read_text())
    left, right = scientific_only(frozen), scientific_only(rerun)
    replay = compare(left, right)
    rows = [case_profile(r, native, released) for r in rerun["cases"]]
    run.write(run.OUT / "profiles.json", {"scope": "post-outcome descriptive source and native role profiles",
              "first_run_sha256": run.source_sha((Path(__file__).parent / "ledger.json").read_bytes()),
              "scientific_replay_equal": replay, "scientific_bitwise_values_equal": left == right, "cases": rows})


if __name__ == "__main__":
    main()
