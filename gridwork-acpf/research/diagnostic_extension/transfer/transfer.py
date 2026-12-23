"""Repeat the preregistered native solver strata and retain source, state, trace and receipts."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"lab_program/panel"))
import panel
from intervene import as_snapshot

panel.SCRIPT = HERE/"native.m"
NAMES = ("case2848rte", "case89pegase")
LOADS = (98,100,102)
TREATMENTS = ("basic","original_qlim","widened_qlim")
NATIVE_PIN = "1a828c7af590714499284e36ee9c81273388c594"

def condition(base, percent, widen):
    case=deepcopy(base)
    ref={int(b[0]) for b in case["bus"] if b[1]==3}
    if len(ref)!=1:
        raise ValueError("Trial requires exactly one source reference")
    for b in case["bus"]:
        b[2] *= percent/100
        b[3] *= percent/100
    changed=[]
    for i,g in enumerate(case["gen"],1):
        if widen and g[7]>0 and int(g[0]) in ref:
            g[3],g[4]=1e7,-1e7
            changed.append(i)
    return case,ref.pop(),changed

def bus_output(state,case,n):
    pos=state["bus_ids"].index(n)
    scheduled=sum(g[1] for g in case["gen"] if int(g[0])==n and g[7]>0)
    pg,qg=state["generation_by_bus_mva"][pos]
    return {"source_bus":n,"source_pg_mw":scheduled,"pg_mw":pg,
            "qg_mvar":qg,"pg_minus_schedule_mw":pg-scheduled,
            "vm_pu":state["vm_pu"][pos],
            "final_native_bus_type":state.get("final_bus_types",[None]*len(state["bus_ids"]))[pos]}

def main():
    name=os.environ["SWEEP_CASE"]
    percent=int(os.environ["SWEEP_PERCENT"])
    if name not in NAMES or percent not in LOADS:
        raise ValueError("Unknown registered trial stratum")
    if panel.git(panel.PRODUCT,"rev-parse","HEAD")!=panel.PIN or panel.git(panel.MP,"rev-parse","HEAD")!=NATIVE_PIN:
        raise ValueError("Wrong native engine checkout")
    out=panel.OUT;out.mkdir(parents=True,exist_ok=True)
    src=out/"source.mat"
    exported=panel.octave(name,"export",src)
    if exported.returncode:
        raise RuntimeError(exported.stderr.decode(errors="replace"))
    baseline=panel.source(src)
    regex="(^|[^[:alnum:]_])"+name+"([^[:alnum:]_]|$)"
    hits=panel.git(panel.PRODUCT.parent,"grep","-i","-l","-E",regex,panel.PIN,"--","gridwork-acpf",".github/workflows")
    meta={"case":name,"load_percent":percent,"base_mva":baseline["baseMVA"],"buses":len(baseline["bus"]),
          "generators":len(baseline["gen"]),"branches":len(baseline["branch"]),
          "source_file_sha256":panel.sha((panel.MP/"data"/(name+".m")).read_bytes()),
          "prior_name_mentions_at_engine_pin":hits.splitlines(),"matpower":NATIVE_PIN,"powergrid":panel.PIN,
          "harness_commit":os.environ.get("GITHUB_SHA"),"python":sys.version.split()[0],
          "octave":panel.exe(["octave-cli","--version"]).stdout.decode().splitlines()[0],
          "numpy":panel.np.__version__,"scipy":panel.scipy.__version__}
    cells,pairs=[],[]
    matpower={}
    with TemporaryDirectory() as tmp, panel.running_server(Path(tmp)/"trial.sqlite") as port:
        for treatment in TREATMENTS:
            profile="basic" if treatment=="basic" else "qlim"
            case,ref,changed=condition(baseline,percent,treatment=="widened_qlim")
            directory=out/treatment;directory.mkdir(exist_ok=True)
            snapshot=directory/"condition.mat"
            as_snapshot(snapshot,case)
            # Compare the actual MATPOWER input bytes converted back from its snapshot.
            if panel.source(snapshot)!=case:
                raise ValueError("Native engines received different source rows")
            panel.dump(directory/"input.json",case)
            states=[]
            case_cells=[]
            for engine in ("matpower","powergrid"):
                prefix=directory/engine
                row,state=panel.evaluate(port,name,profile,engine,case,snapshot,prefix)
                row.update(treatment=treatment,load_percent=percent,source_reference=ref,
                           changed_q_rows_1based=changed)
                row.pop("worst_witnesses",None)
                if state:
                    row["reference_output"]=bus_output(state,case,ref)
                    if name=="case2848rte": row["bus19"]=bus_output(state,case,19)
                    row["state_sha256"]=panel.sha(panel.encode(state))
                    if engine=="matpower":
                        row["native_reference_trace"]=state["native_trace"]
                        row["native_transcript_sha256"]=panel.sha((directory/"matpower.native.json.trace.txt").read_bytes())
                        matpower[treatment]=state
                cells.append(row);case_cells.append(row);states.append(state)
            pair={"case":name,"load_percent":percent,"treatment":treatment,
                  "statuses":[r["status"] for r in case_cells],"decisions":[r.get("decision") for r in case_cells]}
            if all(s is not None for s in states):
                pair.update(panel.compare(case,*states))
            pairs.append(pair)
    self_gap=None
    if "original_qlim" in matpower and "widened_qlim" in matpower:
        self_gap=panel.compare(baseline,matpower["original_qlim"],matpower["widened_qlim"])
    ledger={"metadata":meta,"cells":cells,"pairs":pairs,"matpower_before_vs_after":self_gap}
    panel.dump(out/"stratum.json",ledger)
    print("STRATUM "+json.dumps({"case":name,"load_percent":percent,"pairs":pairs},allow_nan=False))

if __name__=="__main__":
    main()
