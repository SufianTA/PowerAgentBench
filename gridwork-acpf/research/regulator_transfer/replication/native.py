"""Prospectively locked replication of the regulator-policy study at native Q capability."""
import argparse
import base64
from collections import Counter
from copy import deepcopy
import gzip
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

import numpy
import scipy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiment import MATPOWER_COMMIT, canonical, describe, digest, one, scenario
from normalization import convert_missing_regulators
from risk import screen

CASES = ("case30", "case_ACTIVSg500", "case1354pegase", "case1951rte", "case2383wp")
QD = (.8, 1., 1.1, 1.2)
PROTOCOL = "dff01a7f2f99327fc02603b9ff80b4398a9006cb"


def normalized_case(source):
    case, changed = convert_missing_regulators(source)
    online = {int(g[0]) for g in source["gen"] if g[7] > 0}
    expected = [int(b[0]) for b in source["bus"] if b[1] == 2 and int(b[0]) not in online]
    if expected != changed:
        raise ValueError("Normalization changed unexpected buses")
    undo = deepcopy(case)
    for bus in undo["bus"]:
        if int(bus[0]) in changed:
            bus[1] = 2
    if undo != source:
        raise ValueError("Normalization changed fields outside the declared PV bus set")
    return case, changed


def condition(case, factor):
    op = deepcopy(case)
    for bus in op["bus"]:
        if factor != 1.0:
            bus[3] *= factor
    if op["gen"] != case["gen"] or op["branch"] != case["branch"]:
        raise ValueError("Changed a generator/branch input")
    if any(row[:3] + row[4:] != old[:3] + old[4:] for row, old in zip(op["bus"], case["bus"])):
        raise ValueError("Changed a bus input outside Q demand")
    return op


def short(row):
    fc, freeze, release = row["forecast"] or {}, row["freeze"] or {}, row["release"] or {}
    audit = freeze.get("audit") or {}
    return dict(case=row["case"], qd_factor=row["qd_factor"], status=row["status"],
                label=row["primary_label"], basic=row["basic"] and row["basic"]["status"],
                forecast_status=fc.get("status"), initial=fc.get("n_initial"), any_limit=fc.get("any_limit"),
                multiple=fc.get("multiple_limits"), screen=fc.get("first_order"),
                predicted_buses=fc.get("predicted_buses"), freeze=freeze.get("status"),
                release=release.get("status"), postsolve_gate=(not audit.get("passed", False)),
                wrong=sorted(audit.get("wrong_direction_buses",[])), difference=row.get("difference"),
                case_sha256=row.get("case_sha256"), basic_steps=(row["basic"] or {}).get("newton_updates"),
                freeze_steps=freeze.get("incremental_newton_updates"), release_steps=release.get("incremental_newton_updates"))


def counts(rows, method):
    valid = [r for r in rows if r["label"] is not None and r[method] is not None]
    result = Counter({k:0 for k in ("tp", "fp", "tn", "fn")})
    for row in valid:
        result[{(True,True):"tp",(True,False):"fn",(False,True):"fp",(False,False):"tn"}[row["label"],row[method]]] += 1
    return dict(result, scored=len(valid))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--case-dir", type=Path, required=True)
    p.add_argument("--matpower", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    revision = subprocess.check_output(["git","-C",str(args.matpower),"rev-parse","HEAD"],text=True).strip()
    if revision != MATPOWER_COMMIT:
        raise ValueError("Unexpected MATPOWER source revision")
    sources, rows = {}, []
    for name in CASES:
        raw = (args.case_dir/(name+".json")).read_bytes()
        source = json.loads(raw)
        case, changed = normalized_case(source)
        sources[name] = dict(source_sha256=digest((args.matpower/"data"/(name+".m")).read_bytes()),
                             evaluated_json_sha256=digest(raw), source_canonical_sha256=digest(canonical(source)),
                             normalized_sha256=digest(canonical(case)), original_type_for_changed=2,
                             normalized_type_for_changed=1, changed_pv_to_pq=changed,
                             source_info=describe(source)[1], normalized_info=describe(case)[1])
        for factor in QD:
            op = condition(case, factor)
            # The original entry point's two neutral multipliers preserve input values.
            if scenario(op,1.0,1.0) != op:
                raise ValueError("Neutral original entry transforms changed numeric inputs")
            row = one(op,name,1.0,1.0,screen)
            row["qd_factor"] = factor
            if "case_sha256" in row and row["case_sha256"] != digest(canonical(scenario(op,1.0,1.0))):
                raise ValueError("Executed input hash mismatch")
            rows.append(row)
            print(name,factor,row["status"],row["primary_label"],flush=True)
    metadata = dict(protocol=PROTOCOL, git_commit=os.getenv("GITHUB_SHA"), matpower_commit=revision,
                    numpy=numpy.__version__, scipy=scipy.__version__, python=platform.python_version())
    brief = [short(x) for x in rows]
    metrics = {name:counts(brief,name) for name in ("any_limit","multiple","screen","postsolve_gate")}
    by = {}
    for name in CASES:
        subset = [r for r in brief if r["case"] == name]
        native = next(r for r in subset if r["qd_factor"] == 1.0)
        by[name] = dict(attempts=len(subset),determinate=sum(r["label"] is not None for r in subset),
                        positives=[r["qd_factor"] for r in subset if r["label"] is True],
                        native_status=native["status"],native_label=native["label"],native_difference=native["difference"],
                        changed_pv_to_pq=sources[name]["changed_pv_to_pq"])
    complete = dict(metadata=metadata,sources=sources,rows=rows)
    compact = dict(metadata=metadata,by_case=by,metrics=metrics,rows=brief)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, data in (("full",complete),("summary",compact)):
        raw = json.dumps(data,separators=(",",":"),allow_nan=False).encode()
        packed = gzip.compress(raw,mtime=0)
        (args.out/(name+".json.gz")).write_bytes(packed)
        if name == "summary":
            (args.out/"summary.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
        encoded = base64.b64encode(packed).decode()
        for start in range(0,len(encoded),3000):
            print("REPLICATION_DATA",name,start,encoded[start:start+3000])
        print(name,"sha256",digest(packed),"bytes",len(packed))
    print("METRICS",json.dumps(metrics))
    for name in CASES:
        print("TEMPLATE",name,json.dumps(by[name]))


if __name__ == "__main__":
    main()
