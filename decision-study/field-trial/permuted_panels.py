"""Replay frozen participants on the originally issued curator panels in isolated processes."""
import hashlib
import json
import os
from pathlib import Path
import sys

from evaluate import check_panel, score
from run_study import run_agent, run_baseline


def load(root, filename):
    path, = Path(root).rglob(filename)
    return json.loads(path.read_text())



def relabel(panel, key):
    """Reissue the same physical rows using fixed, different opaque identities."""
    from evaluate import digest
    rename={r["id"]:hashlib.sha256(("id-sensitivity-v1/"+r["id"]).encode()).hexdigest()[:24] for r in panel["cases"]}
    if len(set(rename.values()))!=len(rename): raise ValueError("ID collision")
    changed={k:v for k,v in panel.items() if k!="panel_id"}
    changed["cases"]=sorted(({"id":rename[r["id"]],"input":r["input"]} for r in panel["cases"]),key=lambda r:r["id"])
    changed["panel_id"]=digest(changed)
    answers={**key,"panel_id":changed["panel_id"]}
    for field in ("truth","source_hashes"):
        answers[field]={rename[k]:v for k,v in key[field].items()}
    answers["pairs"]=[{k:(v if k=="network" else rename[v]) for k,v in row.items()} for row in key["pairs"]]
    check_panel(changed)
    return changed,answers


def run():
    summary = {}
    for arm in ("natural", "stress"):
        for split in ("holdout", "development"):
            name = arm+"_"+split
            panel = load("curator-public", name+".json")
            key = load("curator-answers", name+"_key.json")
            check_panel(panel)
            if key["panel_id"] != panel["panel_id"]:
                raise ValueError("Wrong answer key")
            panel,key = relabel(panel,key)
            methods = {}
            for method in ("fixed", "dc", "budgeted", "participant-a", "participant-b"):
                if method.startswith("participant"):
                    command = ["docker","run","--rm","-i","--network=none","--read-only","--cap-drop=ALL",
                               "--security-opt=no-new-privileges","--user","10001:10001","--memory=512m","--cpus=2",
                               "--pids-limit=32","--tmpfs","/tmp:rw,noexec,nosuid,size=12m",
                               "-e","OPENBLAS_NUM_THREADS=1","-e","OMP_NUM_THREADS=1","frozen-operators","python","-B","/code/"+method+".py"]
                    submission = run_agent(panel,command,timeout=240)
                else:
                    submission = run_baseline(panel,method)
                result = score(key,submission)
                methods[method] = {"queries":result["recorded_queries"],"metrics":result["metrics"],"by_network":result["by_network"]}
                if result["recorded_queries"] > key["budget"]:
                    raise ValueError("Exceeded budget")
            summary[name] = {"panel":panel["panel_id"],"budget":panel["budget"],"methods":methods}
            print("PANEL",name,json.dumps({m:{k:v["metrics"][k] for k in ("cases","correct","correct_flip_pairs","flip_pairs","missed_overloads","false_alarms","abstentions","correct_order_pairs")} for m,v in methods.items()}),flush=True)
    Path("issued-panel-scores.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    run()
