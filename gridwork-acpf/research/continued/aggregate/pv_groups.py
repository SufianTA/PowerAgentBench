"""Solve a fixed-dispatch AC case using a common-target PV equivalent. Output is JSON."""
import argparse
import hashlib
import inspect
import json
from pathlib import Path
import sys

from equivalent import prepare, UnsupportedCase


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def check_network(case):
    adjacency = {row[0]: set() for row in case["bus"]}
    for branch in case["branch"]:
        if len(branch) < 13 or branch[0] not in adjacency or branch[1] not in adjacency:
            raise UnsupportedCase("invalid branch or endpoint")
        if branch[10]:
            a, b = branch[:2]
            adjacency[a].add(b)
            adjacency[b].add(a)
    reached = set()
    pending = [next(iter(adjacency))]
    while pending:
        bus = pending.pop()
        if bus not in reached:
            reached.add(bus)
            pending.extend(adjacency[bus] - reached)
    if len(reached) != len(adjacency):
        raise UnsupportedCase("requires one connected energized network")
    if any(len(r) < 13 or r[9] <= 0 for r in case["bus"]):
        raise UnsupportedCase("invalid bus row or base voltage")


def solve(source, limits):
    import numpy as np
    import pandapower as pp
    from pandapower.converter.pypower.from_ppc import from_ppc
    if Path(__file__).with_name("gridwork_projection.py").is_file():
        from gridwork_projection import project
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "adapter_revision_trial/upstream"))
        from measure import project

    equiv = prepare(source)
    case = equiv.case
    check_network(case)
    ppc = {key: np.array(value, dtype=float) if key in ("bus", "gen", "branch") else value
           for key, value in case.items()}
    net = from_ppc(ppc, f_hz=60, validate_conversion=False)
    pp.runpp(net, algorithm="nr", calculate_voltage_angles=True, init="flat", numba=False, lightsim2grid=False,
             enforce_q_lims=limits, trafo_model="pi", tolerance_mva=1e-10, max_iteration=50)
    if not net.converged:
        raise ValueError("native solver did not converge")
    state, mapping = project(case, net)
    actual = [unit["mva"] for unit in mapping["gen"]]
    rows = equiv.source_results(actual)
    allocations = {u.row: (i, len(group)) for i, group in enumerate(equiv.source_groups) for u in group}
    outputs = []
    for i, (bus, (p, q)) in enumerate(zip(source["gen"], rows)):
        equivalent_row, count = allocations.get(i, (None, 0))
        if count > 1:
            method = "scheduled P and range-allocated Q"
        else:
            method = "native" if count else "offline"
        outputs.append({"source_row_1based": i+1, "bus": int(bus[0]), "online": bus[7] > 0,
                        "p_mw": p, "q_mvar": q, "origin": method,
                        "native_input_row_1based": equivalent_row+1 if equivalent_row is not None else None})
    modes = []
    bus_type = {int(r[0]): int(r[1]) for r in case["bus"]}
    vm = dict(zip(state["bus_ids"], state["vm_pu"]))
    for row, reading in zip(case["gen"], actual):
        bus = int(row[0])
        if bus_type[bus] == 3 and limits and not row[4]-1e-5 <= reading[1] <= row[3]+1e-5:
            raise UnsupportedCase("slack reactive limit would require reference reassignment")
        if bus_type[bus] != 2:
            continue
        gap = vm[bus] - row[5]
        q = reading[1]
        if abs(gap) <= 1e-7 and (not limits or row[4]-1e-5 <= q <= row[3]+1e-5):
            mode = "at_target"
        elif limits and gap < 0 and abs(q-row[3]) <= 1e-5:
            mode = "upper_limit"
        elif limits and gap > 0 and abs(q-row[4]) <= 1e-5:
            mode = "lower_limit"
        else:
            raise ValueError(f"regulator condition unresolved at bus {bus}")
        modes.append({"bus": bus, "mode": mode, "q_mvar": q, "target_pu": row[5],
                      "vm_pu": vm[bus], "qmin_mvar": row[4], "qmax_mvar": row[3]})
    native_path = Path(inspect.getfile(from_ppc))
    outcome = {"schema": "powergrid.pv-equivalent.1", "profile": "q-limits" if limits else "basic",
               "source_sha256": fingerprint(source), "equivalent_sha256": fingerprint(case),
               "pandapower_version": pp.__version__, "converter_sha256": hashlib.sha256(native_path.read_bytes()).hexdigest(),
               "state": state, "source_generators": outputs, "pv_controls": modes,
               "native_equivalent_generator_readings": mapping["gen"]}
    # Reject partial-island NaNs, even if the native solver reports convergence.
    json.dumps(outcome, allow_nan=False)
    return outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, help="MATPOWER v2 JSON arrays")
    parser.add_argument("--limits", action="store_true", help="enforce aggregate reactive limits at controlled buses")
    args = parser.parse_args()
    try:
        result = solve(json.loads(args.case.read_bytes()), args.limits)
    except (ValueError, RuntimeError, KeyError, IndexError, OSError, TypeError) as exc:
        parser.exit(2, f"{type(exc).__name__}: {exc}\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
