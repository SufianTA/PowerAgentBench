"""Check enabled, disabled and removed original circuits in the pinned native importer."""
import argparse
import hashlib
import inspect
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


UPSTREAM = "9860f086ccfa9b3a578b5a7c5c6a536e832fa183"


def observe(plant, kind, enabled, tested_first):
    pp, from_ppc = plant
    voltage2 = 110 if kind == "line" else 33
    backup = [1, 2, .02, .18, 0, 100, 100, 100, 1, 0, 1, -360, 360]
    tap = 1.025 if kind == "trafo" else 0
    test = [1, 2, .01, .15, 0, 100, 100, 100, tap, 0, int(bool(enabled)), -360, 360]
    branches = [backup] if enabled is None else ([test, backup] if tested_first else [backup, test])
    case = {
        "version": "2", "baseMVA": 100.,
        "bus": np.array([[1, 3, 0, 0, 0, 0, 1, 1, 0, 110, 1, 1.1, .9],
                         [2, 1, 25, 10, 0, 0, 1, 1, 0, voltage2, 1, 1.1, .9]], float),
        "gen": np.array([[1, 0, 0, 200, -200, 1, 100, 1, 250, -250]], float),
        "branch": np.array(branches, float),
    }
    net = from_ppc(case, f_hz=60, validate_conversion=False)
    pp.runpp(net, algorithm="nr", init="flat", calculate_voltage_angles=True,
             trafo_model="pi", numba=False, lightsim2grid=False, enforce_q_lims=False,
             tolerance_mva=1e-9, max_iteration=50)
    state = {"load_vm_pu": float(net.res_bus.at[2, "vm_pu"])}
    if enabled is None:
        return state
    source_row = 0 if tested_first else 1
    match = net._from_ppc_lookups["branch"].loc[source_row]
    native_index = int(match.element)
    assert match.element_type == kind
    sides = ("hv", "lv") if kind == "trafo" else ("from", "to")
    state.update(source_row_1based=source_row+1, native_online=bool(net[kind].at[native_index, "in_service"]),
                 terminals=[float(net["res_"+kind].at[native_index, field+"_"+side+"_"+unit])
                            for side in sides for field, unit in (("p","mw"),("q","mvar"))])
    return state


def run(mode, checkout):
    checkout = checkout.resolve()
    actual = subprocess.check_output(["git","-C",str(checkout),"rev-parse","HEAD"],text=True).strip()
    if actual != UPSTREAM:
        raise ValueError(f"Expected {UPSTREAM}, got {actual}")
    sys.path.insert(0,str(checkout))
    import pandapower as pp
    from pandapower.converter.pypower.from_ppc import from_ppc
    path = Path(inspect.getfile(from_ppc)).resolve()
    if path != checkout / "pandapower/converter/pypower/from_ppc.py":
        raise ValueError("Native converter was imported from another checkout")
    receipt = {"upstream":actual, "mode":mode, "converter_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
               "cases":[]}
    for kind in ("line", "trafo", "impedance"):
        for tested_first in (False, True):
            cases = {name:observe((pp,from_ppc),kind,value,tested_first)
                     for name,value in (("on",True),("off",False),("removed",None))}
            on,off,removed = (cases[k] for k in ("on","off","removed"))
            assert on["native_online"] and max(map(abs,on["terminals"])) > 1
            assert abs(on["load_vm_pu"] - removed["load_vm_pu"]) > 1e-5
            if mode == "fixed" or kind == "line":
                assert not off["native_online"] and max(map(abs,off["terminals"])) < 1e-8
                assert abs(off["load_vm_pu"] - removed["load_vm_pu"]) < 1e-9
            else:
                assert off["native_online"]
                assert max(abs(x-y) for x,y in zip(off["terminals"],on["terminals"])) < 1e-8
                assert abs(off["load_vm_pu"] - on["load_vm_pu"]) < 1e-9
            receipt["cases"].append({"kind":kind,"test_row_first":tested_first,"states":cases})
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("stock","fixed"))
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    result = run(args.mode,args.checkout)
    if args.receipt:
        with args.receipt.open("x", encoding="utf-8") as handle:
            json.dump(result,handle,indent=2,allow_nan=False)
            handle.write("\n")
    print(f"Verified {args.mode} branch behavior for all three native types in both source orders (18 solves).")
