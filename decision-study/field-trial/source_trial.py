"""Replay the frozen public source-rating protocol. No case is replaced after scoring."""
import argparse
from copy import deepcopy
from hashlib import sha1, sha256
from itertools import combinations
import json
import math
from pathlib import Path
import re
import sys

import numpy as np
from pypower.api import ppoption, runopf

from evaluate import TASK, digest, score
from oracle import intact, solve
from run_study import run_agent, run_baseline

SOURCES = {
    "case24_ieee_rts": "00b024c2e583b82452392514d2c22881c708ba7c",
    "case39_epri": "82b0d2d73484786fc5be659059427fc82bd0a5ea",
    "case73_ieee_rts": "5cec51f6e89c36b2f2de7949c8fb6702ce4fc275",
}
POWER = ("p_from_mw", "q_from_mvar", "p_to_mw", "q_to_mvar")


def read_source(path, blob_id):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() != blob_id:
        raise ValueError(f"Unrecognized PGLib source: {path.name}")
    source = re.sub(r"%[^\n]*", "", data.decode("utf-8"))
    out = {"version": "2", "baseMVA": float(re.search(r"mpc\.baseMVA\s*=\s*([\d.]+);", source)[1])}
    for key in ("bus", "branch", "gen", "gencost"):
        block = re.search(r"mpc\." + key + r"\s*=\s*\[(.*?)\];", source, re.S)[1]
        rows = [[float(x) for x in row.split()] for row in block.split(";") if row.strip()]
        out[key] = np.array(rows, dtype=float)
    return out


def design(name, source):
    op = runopf(source, ppoption(VERBOSE=0, OUT_ALL=0, OPF_FLOW_LIM=0))
    if not op["success"]:
        raise ValueError(f"AC OPF did not converge for {name}")
    branch = source["branch"]
    bus_kv = {r[0]: r[9] for r in source["bus"]}
    # Non-transformer line: matching nominal bus kV, neutral tap and no phase shift.
    lines = [i for i, r in enumerate(branch) if r[10] > 0 and r[8] in (0, 1) and r[9] == 0
             and bus_kv[r[0]] == bus_kv[r[1]]]
    def fraction(i):
        r = op["branch"][i]
        return max(math.hypot(*r[13:15]), math.hypot(*r[15:17])) / r[5]
    monitor = max((i for i in lines if branch[i, 5] > 0), key=lambda i: (fraction(i), -i))
    pairs = list(combinations((i for i in lines if i != monitor), 2))
    pairs.sort(key=lambda pair: sha256(f"{name}/{pair[0]}/{pair[1]}".encode()).digest())
    if len(pairs) < 8:
        raise ValueError("Fewer than eight distinct line pairs")
    bus = source["bus"].copy()
    gen = source["gen"].copy()
    bus[:, 7:9] = [1., 0.]
    ref = set(bus[bus[:, 1] == 3, 0])
    voltage = dict(op["bus"][:, [0, 7]])
    gen[:, 1] = op["gen"][:, 1]
    gen[:, 2] = 0.
    gen[:, 5] = [voltage[r[0]] for r in gen]
    candidates = [i for i, r in enumerate(gen) if r[7] > 0 and r[0] not in ref]
    capacity, donor, receiver = max(
        ((min(gen[i, 1] - gen[i, 9], gen[j, 8] - gen[j, 1]), i, j)
         for i in candidates for j in candidates if gen[i, 0] != gen[j, 0]),
        key=lambda x: (x[0], -x[1], -x[2]))
    delta = min(10., capacity / 4)
    if delta <= 0:
        raise ValueError("No feasible generator transfer")
    groups = []
    for outage in pairs[:8]:
        case = dict(baseMVA=float(source["baseMVA"]), bus=bus.tolist(), branch=branch.tolist(),
                    gen=gen.tolist(), monitor_row=monitor, outage_rows=list(outage),
                    limit_mva=float(branch[monitor, 5]))
        changed = deepcopy(case)
        changed["gen"][donor][1] -= delta
        changed["gen"][receiver][1] += delta
        permuted = deepcopy(changed)
        permuted["gen"].reverse()
        groups.append(dict(base=case, changed=changed, permuted=permuted))
    return groups, dict(monitor=monitor, source_rating_mva=float(branch[monitor, 5]),
                        initial_loading_fraction=fraction(monitor), donor=donor, receiver=receiver,
                        transfer_mw=delta, outage_rows=[list(x) for x in pairs[:8]])


def measured(case, fn):
    try:
        result = fn(case)
    except (ValueError, ArithmeticError, RuntimeError) as exc:
        return {"status": "unavailable", "reason": str(exc)}
    return {"status": "ok", **result}


def make_trial(name, groups):
    public, truth, pairs, diagnostics, exports = [], {}, [], {}, []
    for n, group in enumerate(groups):
        ids = {"network": name}
        for role, case in group.items():
            case_id = sha256(f"source-rating-v1/{name}/{n}/{role}".encode()).hexdigest()[:24]
            ids[role] = case_id
            public.append({"id": case_id, "input": case})
            before, after = measured(case, intact), measured(case, solve)
            keys = ("status", "max_terminal_mva", "overload") if after["status"] == "ok" else ("status", "reason")
            truth[case_id] = {k: after[k] for k in keys}
            diagnostics[case_id] = {"intact": before, "post": after}
            exports.append({"id": case_id, "network_input": case, "reference": after})
        pairs.append(ids)
    panel = {"task": TASK, "budget": 8, "cases": sorted(public, key=lambda r: r["id"])}
    panel["panel_id"] = digest(panel)
    key = {"task": TASK, "panel_id": panel["panel_id"], "budget": 8, "split": "source-rating",
           "networks": [name], "pairs": pairs, "truth": truth,
           "source_hashes": {r["id"]: digest(r["input"]) for r in public}}
    return panel, key, diagnostics, exports


def limits(row, phase):
    if row["status"] != "ok":
        return None
    return max(v for k, v in row["limit_excess"].items()
               if phase == "intact" or k != "rating_mva") < 1e-5


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("participant", type=Path)
    parser.add_argument("output", type=Path)
    opts = parser.parse_args()
    opts.output.mkdir(parents=True, exist_ok=False)
    summary, native = {}, []
    def save(path, data):
        path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for name, blob in SOURCES.items():
        model = read_source(opts.sources / f"pglib_opf_{name}.m", blob)
        groups, selection = design(name, model)
        panel, key, diagnostics, exports = make_trial(name, groups)
        native.extend(exports)
        folder = opts.output / name
        folder.mkdir()
        for filename, value in (("public", panel), ("key", key), ("physical-readings", diagnostics)):
            save(folder / f"{filename}.json", value)
        submissions = {m: run_baseline(panel, m) for m in ("fixed", "dc", "budgeted")}
        submissions["frozen_policy"] = run_agent(panel, [sys.executable, str(opts.participant.resolve())])
        methods = {}
        for method, answer in submissions.items():
            result = score(key, answer)
            save(folder / f"{method}.json", {"submission": answer, "score": result})
            methods[method] = {"queries": result["recorded_queries"], **result["metrics"]}
        physics = {phase: {"finite": sum(d[phase]["status"] == "ok" for d in diagnostics.values()),
                           "within_other_limits": sum(limits(d[phase], phase) is True for d in diagnostics.values())}
                   for phase in ("intact", "post")}
        summary[name] = {"selection": selection, "methods": methods, "physics": physics}
        print(name, {k: (v["correct"], v["assessed_cases"], v["correct_flip_pairs"], v["flip_pairs"])
                     for k, v in methods.items()}, physics, flush=True)
    save(opts.output / "source-summary.json", summary)
    save(opts.output / "native-inputs.json", native)


if __name__ == "__main__":
    main()
