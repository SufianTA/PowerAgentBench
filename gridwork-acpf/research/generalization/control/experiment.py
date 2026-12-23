"""Paired native case1888rte experiment. Publish only derived case-level evidence."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.io import loadmat, savemat
from pypower.makeYbus import makeYbus

TMP = Path(os.environ["CONTROL_TMP"])
KIT = Path(os.environ["CONTROL_KIT"])
sys.path.insert(0, str(KIT))
from solve import solve
from regulation_audit.check import audit_state

ARMS = {
    "original": (),
    "orphan_pq": ("pq",),
    "orphan_condenser": ("condenser",),
    "bus_vm": ("bus_vm",),
    "gen_vg": ("gen_vg",),
    "orphan_pq_bus_vm": ("pq", "bus_vm"),
    "orphan_pq_gen_vg": ("pq", "gen_vg"),
    "pq_start_shift": ("pq", "pq_start"),
    "rating_sham": ("rating",),
    "unit_order_817": ("order817",),
    "unit_order_973": ("order973",),
    "unit_order_both": ("order817", "order973"),
    "unit_order_both_bus_vm": ("order817", "order973", "bus_vm"),
    "unit_order_both_gen_vg": ("order817", "order973", "gen_vg"),
    "unit_order_both_pq_gen_vg": ("order817", "order973", "pq", "gen_vg"),
    "offline_order_sham": ("offline_sham",),
    "distinct_bus_order_sham": ("distinct_bus_sham",),
}
FIELDS = ("bus", "gen", "branch")
STATE_PROBES = (58, 1689, 1724, 1776, 817, 973, 1320, 1321)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def copy_case(original, steps):
    case = deepcopy(original)
    buses = {int(row[0]): row for row in case["bus"]}
    gens = case["gen"]
    groups = {i: [] for i in buses}
    for j, row in enumerate(gens):
        groups[int(row[0])].append(j)
    online = {i: [j for j in idx if gens[j][7] > 0] for i, idx in groups.items()}
    orphans = [i for i, row in buses.items() if row[1] == 2 and not online[i]]
    def swap(a, b):
        gens[a], gens[b] = gens[b], gens[a]
    for step in steps:
        if step == "pq":
            for i in orphans:
                buses[i][1] = 1.0
        elif step == "pq_start":
            for i in orphans:
                buses[i][7] += 0.005
        elif step == "condenser":
            for i in orphans:
                unit = [0.0] * len(gens[0])
                unit[:10] = [float(i), 0., 0., 1e5, -1e5, buses[i][7], case["baseMVA"], 1., 0., 0.]
                gens.append(unit)
        elif step in ("bus_vm", "gen_vg"):
            for i, row in buses.items():
                unit_indices = [j for j in groups[i] if gens[j][7] > 0]
                if row[1] not in (2, 3) or not unit_indices:
                    continue
                target = row[7] if step == "bus_vm" else gens[unit_indices[0]][5]
                row[7] = target
                for j in unit_indices:
                    gens[j][5] = target
        elif step in ("order817", "order973"):
            i = int(step[5:])
            swap(groups[i][0], online[i][0])
        elif step == "offline_sham":
            a, b = [j for j in groups[817] if gens[j][7] == 0]
            swap(a, b)
        elif step == "distinct_bus_sham":
            # Distinct single-unit groups change file order without changing local order.
            a, b = [v[0] for v in groups.values() if len(v) == 1][:2]
            swap(a, b)
        elif step == "rating":
            case["branch"][0][5] += 1.
        else:
            raise ValueError(step)
    return case


def prepare():
    m = loadmat(TMP / "original.mat", simplify_cells=True)["mpc"]
    original = {"version": "2", "baseMVA": float(m["baseMVA"])}
    for field in FIELDS:
        original[field] = np.atleast_2d(m[field]).astype(float).tolist()
    for arm, steps in ARMS.items():
        case = copy_case(original, steps)
        (TMP / (arm + ".json")).write_bytes(encoded(case))
        mpc = {**case, **{k: np.asarray(case[k], dtype=float) for k in FIELDS}}
        savemat(TMP / (arm + ".input.mat"), {"mpc": mpc})
        check = loadmat(TMP / (arm + ".input.mat"), simplify_cells=True)["mpc"]
        assert all(np.array_equal(check[k], case[k]) for k in FIELDS)
        assert check["baseMVA"] == case["baseMVA"] and check["version"] == case["version"]
    (TMP / "arms.txt").write_text("\n".join(ARMS) + "\n")


def native_state(arm, case):
    path = TMP / (arm + ".native.mat")
    if not path.is_file():
        raise ValueError((TMP / (arm + ".error")).read_text())
    r = loadmat(path, simplify_cells=True)
    if not r["ok"]:
        raise ValueError("Native MATPOWER did not converge")
    bus, gen, branch = [np.atleast_2d(r["solution"][k]) for k in FIELDS]
    ids = bus[:, 0].astype(int).tolist()
    assert ids == [int(x[0]) for x in case["bus"]]
    where = {i: j for j, i in enumerate(ids)}
    pq = np.zeros((len(ids), 2))
    for row in gen[gen[:, 7] > 0]:
        pq[where[int(row[0])]] += row[1:3]
    return dict(converged=True, bus_ids=ids, vm_pu=bus[:, 7].tolist(), va_deg=bus[:, 8].tolist(),
                generation_by_bus_mva=pq.tolist(), branch_from_mva=branch[:, 13:15].tolist(),
                branch_to_mva=branch[:, 15:17].tolist())


def check_summary(report):
    return {k: report[k] for k in ("decision", "reason", "failing_checks", "max_residuals",
                                    "pv_checked", "pv_violations") if k in report}


def witness(array, labels):
    arr = np.asarray(array, dtype=float)
    assert np.isfinite(arr).all()
    j = int(np.abs(arr).argmax())
    return {"max_abs": float(abs(arr[j])), "signed": float(arr[j]), "id": int(labels[j])}


def terminal_limits(array):
    rows = range(1, len(array) + 1)
    names = ("from_p_mw", "from_q_mvar", "to_p_mw", "to_q_mvar")
    return {n: witness(array[:, j], rows) for j, n in enumerate(names)}


def terminals(state):
    return np.column_stack((state["branch_from_mva"], state["branch_to_mva"]))


def independent(case, state):
    bus, branch = [np.asarray(case[k], dtype=float).copy() for k in ("bus", "branch")]
    ids = [int(n) for n in bus[:, 0]]
    assert ids == state["bus_ids"]
    where = {n: j for j, n in enumerate(ids)}
    f, t = [np.asarray([where[int(n)] for n in branch[:, i]]) for i in (0, 1)]
    bus[:, 0] = np.arange(len(bus))
    branch[:, 0], branch[:, 1] = f, t
    base = case["baseMVA"]
    y, yf, yt = makeYbus(base, bus, branch)
    v = np.array(state["vm_pu"]) * np.exp(1j * np.deg2rad(state["va_deg"]))
    sf = base * v[f] * (yf @ v).conjugate()
    st = base * v[t] * (yt @ v).conjugate()
    term = np.column_stack([sf.real, sf.imag, st.real, st.imag])
    injection = base * v * (y @ v).conjugate()
    generation = np.asarray(state["generation_by_bus_mva"])
    pg = generation[:, 0] - bus[:, 2] - injection.real
    qg = generation[:, 1] - bus[:, 3] - injection.imag
    return {"reported_minus_own_state_terminal": terminal_limits(terminals(state) - term),
            "nodal_reported_minus_reconstructed": {"p_mw": witness(pg, ids), "q_mvar": witness(qg, ids)}}


def compare(case, before, after):
    ids = before["bus_ids"]
    assert ids == after["bus_ids"]
    ref, = [i for i, row in enumerate(case["bus"]) if row[1] == 3]
    vm, va, gen = [np.asarray(after[k]) - np.asarray(before[k])
                   for k in ("vm_pu", "va_deg", "generation_by_bus_mva")]
    va = (va - va[ref] + 180.) % 360. - 180.
    return {"vm_pu": witness(vm, ids), "va_ref_deg": witness(va, ids),
            "pg_mw": witness(gen[:, 0], ids), "qg_mvar": witness(gen[:, 1], ids),
            **terminal_limits(terminals(after) - terminals(before))}


def fingerprint(case, original):
    def counts(k):
        a, b = np.asarray(original[k]), np.asarray(case[k])
        return int(np.count_nonzero(np.any(a != b[:len(a)], axis=1)))
    return {"case_sha256": sha256(encoded(case)).hexdigest(),
            "original_rows_changed": {k: counts(k) for k in FIELDS},
            "gen_rows_added": len(case["gen"]) - len(original["gen"])}


def probe(case, state, mapping=None):
    result = {}
    for n in STATE_PROBES:
        i = state["bus_ids"].index(n)
        bus = case["bus"][i]
        units = [g for g in case["gen"] if g[0] == n and g[7] > 0]
        row = {"source_type": int(bus[1]), "source_vm_pu": bus[7],
               "unique_online_targets_pu": sorted({g[5] for g in units}),
               "solved_vm_pu": state["vm_pu"][i], "solved_q_mvar": state["generation_by_bus_mva"][i][1]}
        if mapping is not None:
            row["mapped_roles"] = dict(Counter(g["kind"] + ("_online" if g["online"] else "_offline")
                                               for g in mapping if g["source_bus"] == n))
        result[str(n)] = row
    return result


def collect():
    original = json.loads((TMP / "original.json").read_bytes())
    base_states = {}
    rows = {}
    for arm in ARMS:
        path = TMP / (arm + ".json")
        case = json.loads(path.read_bytes())
        row = {**fingerprint(case, original), "engines": {}}
        states = {}
        for name in ("matpower", "candidate"):
            try:
                mapping = None
                if name == "matpower":
                    state = native_state(arm, case)
                    full = audit_state(case, state, "basic", 1e-6)
                else:
                    receipt = solve(path, source_start=True)
                    if receipt["solution"] is None:
                        raise ValueError(str(receipt["audit"]))
                    assert not receipt["missing_observations"] and receipt["native_converged"]
                    assert receipt["input_sha256"] == digest(path)
                    state, full = receipt["solution"], receipt["audit"]
                    mapping = receipt["mappings"]["gen"]
                checked = {**independent(case, state), "full_case": check_summary(full),
                           "original_case": check_summary(audit_state(original, state, "basic", 1e-6)),
                           "probes": probe(case, state, mapping)}
                if arm == "original":
                    base_states[name] = state
                if name in base_states:
                    checked["versus_original_same_engine"] = compare(case, base_states[name], state)
                states[name] = state
                row["engines"][name] = checked
            except Exception as err:
                row["engines"][name] = {"error": f"{type(err).__name__}: {err}"}
        if len(states) == 2:
            row["candidate_minus_matpower"] = compare(case, states["matpower"], states["candidate"])
        rows[arm] = row
        print(arm, {k: v.get("full_case", v.get("error")) for k, v in row["engines"].items()}, flush=True)
    archive = Path(os.environ["CONTROL_ARCHIVE"])
    versions = subprocess.check_output(["octave-cli", "--version"], text=True).splitlines()[0]
    result = {"protocol": "4bdfb90fa8f7d134deb3de9d0c48c983817a37a3",
              "followup_protocol": "3f365c461eb4298d209916ab0f18f9fc4b69fad0",
              "run": os.environ["GITHUB_RUN_ID"], "code_commit": os.environ["GITHUB_SHA"],
              "matpower_commit": "1a828c7af590714499284e36ee9c81273388c594",
              "source_m_sha256": digest(Path(os.environ["MATPOWER_ROOT"]) / "data/case1888rte.m"),
              "product_commit": "1ad34a6ae964f07a59622c236cedb815aff6a2f2",
              "solver_archive_sha256": digest(archive), "versions": {"octave": versions, **receipt["versions"]},
              "denominators": {k: len(original[k]) for k in FIELDS}, "base_mva": original["baseMVA"],
              "arms": rows}
    destination = Path(os.environ["CONTROL_EVIDENCE"])
    destination.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    assert len(rows) == len(ARMS)
    assert all("candidate_minus_matpower" in r for r in rows.values())


if __name__ == "__main__":
    {"prepare": prepare, "collect": collect}[sys.argv[1]]()

