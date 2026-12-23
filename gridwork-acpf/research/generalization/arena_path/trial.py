"""Test synthetic .m bytes through the public PowerIO IR/export route and native engines."""
import hashlib
import json
from importlib import metadata
import os
from pathlib import Path
import shutil
import sys

import numpy as np
from scipy.io import loadmat

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ["ARENA_TRIAL_OUT"])
KINDS = ("pv", "ref")
ORDERS = ("offline_first", "online_first")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def names(kind):
    return [kind + "_" + order for order in ORDERS]


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    for kind in KINDS:
        offline, online = names(kind)
        source = HERE / "fixtures" / (offline + ".m")
        shutil.copyfile(source, OUT / source.name)
        prefix, tail = source.read_text().split("mpc.gen = [\n")
        body, after = tail.split("];", 1)
        rows = body.strip().splitlines()
        idx = 1 if kind == "pv" else 0
        assert rows[idx].split()[7] == "0" and rows[idx+1].split()[7] == "1"
        rows[idx], rows[idx+1] = rows[idx+1], rows[idx]
        target = prefix.replace("function mpc = " + offline, "function mpc = " + online)
        target += "mpc.gen = [\n" + "\n".join(rows) + "\n];" + after
        (OUT / (online + ".m")).write_text(target, encoding="utf-8")


def delta(x, y):
    if x is None or y is None:
        return None
    v, s = [float(np.max(np.abs(np.asarray(x[k]) - np.asarray(y[k])))) for k in ("vm_pu", "terminals_pu")]
    return {"max_vm_pu": v, "max_terminal_pu": s, "pass_1e_6_pu": max(v, s) <= 1e-6}


def measured(name, native):
    import pandapower as pp
    import powerio

    file = OUT / (name + ".m")
    row = {"source_sha256": sha(file.read_bytes()), "source_bytes": file.stat().st_size, "stage": "parse",
           "status": "unavailable"}
    try:
        module = powerio.parse(str(file))
        snapshot = powerio.serialize(module)
        restored = powerio.deserialize(snapshot.artifacts[0].data)
        row["stage"] = "emit"
        emitted = powerio.emit(restored, "pandapower-json")
        row["native_json_sha256"] = sha(emitted.text.encode())
        row["diagnostics"] = {label: powerio.diagnostic_records(obj.diagnostics)
                              for label, obj in (("parse", module), ("serialize", snapshot),
                                                 ("deserialize", restored), ("emit", emitted))}
        row["stage"] = "load_native"
        net = pp.from_json_string(emitted.text)
        mapping = emitted.id_map
        buses = [int(x) for x in native["original_bus"][:, 0]]
        bus_lookup = {n: int(mapping["bus"][str(n)]["index"]) for n in buses}
        row["generator_map"] = mapping["gen"]
        inverse = {value: key for key, value in bus_lookup.items()}
        devices = []
        for kind in ("gen", "ext_grid", "sgen"):
            for idx, obj in net[kind].iterrows():
                devices.append({"bus": inverse[int(obj.bus)], "kind": kind, "index": int(idx),
                                "native_name": str(obj["name"]), "online": bool(obj.in_service),
                                "slack": bool(obj.get("slack", False)) if kind == "gen" else kind == "ext_grid",
                                "vg": float(obj.vm_pu) if "vm_pu" in obj else None})
        row["native_devices"] = devices
        row["stage"] = "solve"
        pp.runpp(net, algorithm="nr", calculate_voltage_angles=True, init="flat", numba=False,
                 lightsim2grid=False, enforce_q_lims=False, max_iteration=50, tolerance_mva=1e-9)
        row["stage"] = "project"
        vm = [float(net.res_bus.at[bus_lookup[n], "vm_pu"]) for n in buses]
        power = []
        for b in native["original_branch"]:
            f, t = [int(i) for i in b[:2]]
            rec = mapping["branch"][f"{f}-{t}"]
            assert rec["table"] == "line"
            idx = int(rec["index"])
            pair = ["to", "from"] if rec.get("flip", False) else ["from", "to"]
            assert [int(net.line.at[idx, side+"_bus"]) for side in pair] == [bus_lookup[f], bus_lookup[t]]
            power.append([float(net.res_line.at[idx, col+"_"+side+"_"+unit])/100
                          for side in pair for col,unit in (("p","mw"),("q","mvar"))])
        assert np.isfinite(vm).all() and np.isfinite(power).all()
        row.update(stage="complete", status="assessed", state={"vm_pu": vm, "terminals_pu": power})
    except Exception as exc:
        row["reason"] = f"{type(exc).__name__}: {exc}"
    return row


def main():
    rows = {}
    for kind in KINDS:
        controls = []
        for name in names(kind):
            raw = loadmat(OUT / (name + "-native.mat"))
            assert bool(raw["ok"].item())
            controls.append(raw)
            result = measured(name, raw)
            reference = {"vm_pu": raw["bus"][:,7].tolist(), "terminals_pu": (raw["branch"][:,13:17]/100).tolist()}
            result["reference"] = reference
            result["vs_matpower"] = delta(result.get("state"), reference)
            rows[name] = result
        a, b = controls
        for key in ("original_bus", "original_branch"):
            assert np.array_equal(a[key], b[key])
        order = [0,2,1] if kind == "pv" else [1,0,2]
        assert np.array_equal(a["original_gen"][order, :], b["original_gen"])
        assert (OUT / (names(kind)[0] + ".m")).read_bytes() == (HERE / "fixtures" / (names(kind)[0] + ".m")).read_bytes()
    pairs = {}
    for kind in KINDS:
        before, after = [rows[k] for k in names(kind)]
        pairs[kind] = {"matpower": delta(before["reference"], after["reference"]),
                       "powerio_pandapower": delta(before.get("state"), after.get("state"))}
    out = {"schema": 1, "runner": os.environ["GITHUB_SHA"],
           "powerio_source_commit": "deaec0de574e1418d7ea8095fd72654ad1b85e11",
           "matpower_source_commit": "1a828c7af590714499284e36ee9c81273388c594",
           "versions": {k: metadata.version(k) for k in ("powerio","pandapower","numpy","scipy","pandas")},
           "cases": rows, "permutations": pairs}
    (OUT / "arena-path.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["prepare"]:
        prepare()
    else:
        main()
