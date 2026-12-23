"""Registered follow-up interventions and a conditional two-bus electrical reduction."""
from collections import defaultdict
from copy import deepcopy
import base64
import gzip
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from panel import OUT, PROFILES, compare, dump, encode, evaluate, json, np, post, run_pair, running_server, savemat
from reduce import reduced_pv


def as_snapshot(path,c):
    numeric = {k:np.asarray(c[k],dtype=float) for k in ("bus","gen","branch")}
    if "dcline" in c: numeric["dcline"]=np.asarray(c["dcline"],dtype=float)
    savemat(path,{"mpc":{**numeric,"version":"2","baseMVA":c["baseMVA"]}})

def graph_dist(vm,target,q,lo,hi,base):
    return min(max(abs(vm-target),max(0,lo-q,q-hi)/base),
               max(max(target-vm,0),abs(q-lo)/base),
               max(max(vm-target,0),abs(q-hi)/base))

def measure(c,state):
    """Pointwise regulator consistency. It cannot grade the original unsupported network as a whole."""
    groups=defaultdict(list)
    for g in c["gen"]:
        if g[7]>0: groups[int(g[0])].append(g)
    stateidx={v:i for i,v in enumerate(state["bus_ids"])}
    records,orphans,ambiguous=[],[],[]
    for b in c["bus"]:
        n=int(b[0])
        if b[1]!=2: continue
        gs=groups[n]
        if not gs: orphans.append(n); continue
        if max(g[5] for g in gs)-min(g[5] for g in gs)>1e-6:
            ambiguous.append(n); continue
        q=state["generation_by_bus_mva"][stateidx[n]][1]
        v=state["vm_pu"][stateidx[n]]; target=gs[0][5]
        lo=sum(float(g[4]) for g in gs); hi=sum(float(g[3]) for g in gs)
        d=graph_dist(v,target,q,lo,hi,c["baseMVA"])
        if d>1e-6:
            records.append({"bus":n,"vm":v,"target":target,"q_mvar":q,
                            "lo":lo if math.isfinite(lo) else "-inf",
                            "hi":hi if math.isfinite(hi) else "+inf","distance":d})
    return {"bad":sorted(records,key=lambda r:-r["distance"]),"orphans":orphans,"conflicting_targets":ambiguous}

def summary(pair):
    rows,meas=pair
    return {"pair":meas,"engines":[{"engine":r["engine"],"status":r["status"],
        "decision":r.get("decision"),"reason":r.get("http_reason",r.get("reason"))} for r in rows]}

def perform(port,c,name,profile,states):
    work=OUT/"intervention"
    work.mkdir(exist_ok=True)
    a,b=states
    controls={e:measure(c,st) for e,st in zip(("matpower","powergrid"),states)}
    invalid={r["bus"] for r in controls["matpower"]["bad"]}
    result={"case":name,"profile":profile,"local_control_screens":controls,"interventions":{}}
    ids_by_type={int(r[0]):int(r[1]) for r in c["bus"]}
    def run(label,case,pf="qlim"):
        path=work/(label+".mat"); as_snapshot(path,case)
        dump(work/(label+".input.json"),case)
        return run_pair(port,label,pf,case,path,work)
    for label,bus_types in (("relax_pv",{2}),("relax_reference",{3}),("relax_both",{2,3})):
        new=deepcopy(c)
        changed=[]
        for i,g in enumerate(new["gen"],1):
            if g[7]>0 and ids_by_type[int(g[0])] in bus_types:
                g[3],g[4]=1e7,-1e7
                changed.append(i)
        r=summary(run(label,new)); r["source_generator_rows_1based_changed"]=changed
        result["interventions"][label]=r
    recanonical=deepcopy(c)
    for bus in recanonical["bus"]:
        if int(bus[0]) in controls["matpower"]["orphans"]: bus[1]=1
    if controls["matpower"]["orphans"]:
        info=summary(run("orphan_pv_as_pq",recanonical))
        info["buses_retyped"]=controls["matpower"]["orphans"]
        for engine,old in zip(("matpower","powergrid"),states):
            new=json.loads((work/f"orphan_pv_as_pq-qlim-{engine}.state.json").read_bytes())
            info[engine+"_state_movement"]=compare(c,old,new)
        result["interventions"]["orphan_pv_as_pq"]=info
    localbus=next((r["bus"] for r in controls["matpower"]["bad"]),None)
    if not localbus:
        localbus=next((r["bus"] for r in controls["powergrid"]["bad"]),None)
    if not localbus:
        localbus=next((n for n in sorted((n for n in a["bus_ids"] if ids_by_type[n]==2 and
                                    n not in controls["matpower"]["orphans"] and
                                    n not in controls["matpower"]["conflicting_targets"]),
                                key=lambda n:-abs(a["vm_pu"][a["bus_ids"].index(n)]-
                                                  b["vm_pu"][b["bus_ids"].index(n)]))),None)
    if localbus is not None:
        equivalent={}
        for engine,st in zip(("matpower","powergrid"),states):
            ec,es,det=reduced_pv(c,st,localbus)
            label="two_bus_from_"+engine
            status,report=post(port,ec,es,"qlim")
            dump(work/(label+".candidate.json"),es)
            dump(work/(label+".http.json"),report)
            det.update(http=status,decision=report.get("decision"),checks=report.get("failing_checks"),
                       witnesses=report.get("witnesses"),native_solutions=summary(run(label,ec)))
            det["reduced_case"]=ec
            det["frozen_candidate"]=es
            equivalent[engine]=det
        result["two_bus_fixed_boundary"]=equivalent
    # Recover MP's solved clamps, then change only the local freezing decision.
    types=dict(zip(a["bus_ids"],a["final_bus_types"],strict=True))
    clamped={n for n,k in ids_by_type.items() if k==2 and types[n]==1 and n not in controls["matpower"]["orphans"]}
    originals=a["solved_generator_rows"]
    if len(originals)!=len(c["gen"]): raise ValueError("Lost source generator row identities")
    if invalid and invalid<=clamped and all(types[n]==3 for n,k in ids_by_type.items() if k==3):
        freeze_info={}
        for label,release in (("all_final_clamps_fixed",set()),("release_inconsistent_clamps",invalid)):
            original=deepcopy(c); kept=clamped-release
            for bus in original["bus"]:
                if int(bus[0]) in kept: bus[1]=1
            for g,solved in zip(original["gen"],originals,strict=True):
                if g[0]!=solved[0]: raise ValueError("Generator source identity mismatch")
                if g[7]>0 and int(g[0]) in kept: g[2]=solved[2]
            path=work/(label+".mat"); as_snapshot(path,original)
            row,state=evaluate(port,label,"basic","matpower",original,path,work/(label+"-matpower"))
            info={"released_source_buses":sorted(release),"fixed_count":len(kept),"row_status":row["status"]}
            if state is not None:
                info.update(to_original_matpower=compare(c,state,a),to_original_powergrid=compare(c,state,b),
                            original_graph_bad_buses=[r["bus"] for r in measure(c,state)["bad"]])
            freeze_info[label]=info
        result["frozen_controller_counterfactual"]=freeze_info
    return result

def main():
    panel=json.loads((OUT/"panel.json").read_bytes())
    hardest=panel["hardest"]
    c=hardest["pair"]["case"]; profile=hardest["pair"]["profile"]
    if hardest["tier"] not in (1,2,3,4) or hardest["pair"]["statuses"]!=["converged","converged"]:
        raise RuntimeError("Selected case requires a different registered investigation path")
    case=json.loads((OUT/(c+".json")).read_bytes())
    states=[json.loads((OUT/f"{c}-{profile}-{solver}.state.json").read_bytes()) for solver in ("matpower","powergrid")]
    with TemporaryDirectory() as tmp,running_server(Path(tmp)/"interventions.db") as port:
        data=perform(port,case,c,profile,states)
    dump(OUT/"interventions.json",data)
    raw=base64.b64encode(gzip.compress(encode(data),mtime=0)).decode()
    for i in range(0,len(raw),1200): print(f"CAUSE_LEDGER {i:08d} {raw[i:i+1200]}",flush=True)
    print("CAUSAL_SUMMARY "+json.dumps({"case":c,"profile":profile,
        "bad_buses":{k:[r["bus"] for r in v["bad"]] for k,v in data["local_control_screens"].items()},
        "ablations":{k:v["pair"] for k,v in data["interventions"].items()},
        "reduction":{k:[v["bus"],v["decision"]] for k,v in data.get("two_bus_fixed_boundary",{}).items()},
        "clamp_release":data.get("frozen_controller_counterfactual")}),flush=True)

if __name__=="__main__": main()
