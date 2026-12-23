"""Native two-bus PV permutation trial with a closed-form AC reference."""
import argparse
import hashlib
import inspect
import json
import math
import os
from pathlib import Path
import subprocess


UPSTREAM = "9860f086ccfa9b3a578b5a7c5c6a536e832fa183"
BASE_MVA, X, P_MW, TARGET, OFFLINE_VG = 100., 0.25, 40., 1.04, 1.18
TOLERANCES = {"v_pu": 1e-9, "va_degree": 1e-7, "p_from_mw": 1e-6,
              "q_from_mvar": 1e-6, "p_to_mw": 1e-6, "q_to_mvar": 1e-6}


def reference(pv):
    # V1=1; V2=a+jb. Sending terminal is bus 1, receiving terminal is bus 2.
    b = X * P_MW / BASE_MVA
    if pv:
        a = math.sqrt(TARGET**2 - b**2)
    else:
        # Q2=0 gives a^2 - a + b^2=0. Take the high-voltage root.
        a = (1 + math.sqrt(1 - 4*b*b)) / 2
    scale = BASE_MVA / X
    return {"v_pu": math.hypot(a, b), "va_degree": math.degrees(math.atan2(b, a)),
            "p_from_mw": -b*scale, "q_from_mvar": (1-a)*scale,
            "p_to_mw": b*scale, "q_to_mvar": (a*a+b*b-a)*scale}


def measure(arm, checkout):
    import numpy as np
    import pandapower as pp
    from pandapower.converter.pypower.from_ppc import from_ppc

    converter = Path(inspect.getfile(from_ppc)).resolve()
    if converter != checkout.resolve() / "pandapower/converter/pypower/from_ppc.py":
        raise ValueError("imported converter is outside the specified checkout")
    revision = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
    if revision != UPSTREAM:
        raise ValueError("unexpected upstream revision")
    rows = []
    for offline_first in (False, True):
        ref = [1, 20, 0, 200, -200, 1., BASE_MVA, 1, 300, -300]
        online = [2, P_MW, 0, 200, -200, TARGET, BASE_MVA, 1, 300, -300]
        offline = [2, 10, 0, 200, -200, OFFLINE_VG, BASE_MVA, 0, 300, -300]
        colocated = [offline, online] if offline_first else [online, offline]
        case = {
            "version": "2", "baseMVA": BASE_MVA,
            "gen": np.array([ref, *colocated], dtype=float),
            "bus": np.array([[1, 3, 60, 15, 0, 0, 1, 1, 0, 110, 1, 1.2, .8],
                             [2, 2, 0, 0, 0, 0, 1, TARGET, 0, 110, 1, 1.2, .8]], dtype=float),
            "branch": np.array([[1, 2, 0, X, 0, 250, 250, 250, 0, 0, 1, -360, 360]], dtype=float),
        }
        net = from_ppc(case, f_hz=60, validate_conversion=False)
        pp.runpp(net, algorithm="nr", init="flat", calculate_voltage_angles=True, enforce_q_lims=False,
                 trafo_model="pi", tolerance_mva=1e-10, numba=False, lightsim2grid=False)
        if not net.converged or list(net.line[["from_bus", "to_bus"]].itertuples(index=False, name=None)) != [(1, 2)]:
            raise RuntimeError("unexpected network orientation or convergence")
        lookup = net._from_ppc_lookups["gen"]
        roles = []
        for i, g in enumerate(case["gen"]):
            entry = lookup.loc[i]
            element = net[entry.element_type].loc[entry.element]
            if int(element.bus) != int(g[0]) or bool(element.in_service) != bool(g[7]):
                raise ValueError("native generator lookup lost the source row's bus or status")
            roles.append(str(entry.element_type))
        readings = {"v_pu": float(net.res_bus.at[2, "vm_pu"]), "va_degree": float(net.res_bus.at[2, "va_degree"])}
        readings.update({field: float(net.res_line.iloc[0][field]) for field in list(TOLERANCES)[2:]})
        rows.append({"offline_first": offline_first, "source_row_roles": roles, "readings": readings})
    return {"arm": arm, "upstream_revision": revision,
            "converter_sha256": hashlib.sha256(converter.read_bytes()).hexdigest(),
            "workflow_run": os.environ.get("GITHUB_RUN_ID"), "runner_revision": os.environ.get("GITHUB_SHA"), "rows": rows}


def verify(pair):
    if len(pair) != 2 or [p["arm"] for p in pair] != ["stock", "patched"]:
        raise ValueError("expected one stock and one patched measurement")
    if (pair[0]["converter_sha256"] == pair[1]["converter_sha256"] or
            any(p["upstream_revision"] != UPSTREAM for p in pair) or
            any(pair[0][k] != pair[1][k] for k in ("workflow_run", "runner_revision"))):
        raise ValueError("incompatible source measurements")
    pv = reference(True)
    for packet in pair:
        if [r["offline_first"] for r in packet["rows"]] != [False, True]:
            raise ValueError("missing row-order control")
        for row in packet["rows"]:
            miss = row["offline_first"] and packet["arm"] == "stock"
            expected_roles = ["ext_grid", "sgen", "gen"] if row["offline_first"] and not miss else ["ext_grid", "gen", "sgen"]
            if row["source_row_roles"] != expected_roles or set(row["readings"]) != set(pv):
                raise ValueError("unexpected role assignment or missing reading")
            target = reference(not miss)
            for key, tolerance in TOLERANCES.items():
                if not math.isclose(row["readings"][key], target[key], rel_tol=0, abs_tol=tolerance):
                    raise ValueError(f"{packet['arm']} offline_first={row['offline_first']}: {key} differs from oracle")
            if miss and abs(row["readings"]["v_pu"] - pv["v_pu"]) <= .04:
                raise ValueError("stock offline-first result unexpectedly meets the PV target")
    print("All four native runs agree with their specified circuit equations within the published tolerances.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("measure")
    run.add_argument("arm", choices=["stock", "patched"])
    run.add_argument("checkout", type=Path)
    run.add_argument("output", type=Path)
    check = commands.add_parser("verify")
    check.add_argument("receipts", type=Path, nargs="+")
    args = parser.parse_args()
    if args.command == "measure":
        args.output.write_text(json.dumps(measure(args.arm, args.checkout), indent=2) + "\n")
    else:
        loaded = [json.loads(p.read_text()) for p in args.receipts]
        pair = loaded[0] if len(loaded) == 1 else loaded
        verify(pair)
        print("ANALYTIC_RECEIPT " + json.dumps(pair, separators=(",", ":")))
