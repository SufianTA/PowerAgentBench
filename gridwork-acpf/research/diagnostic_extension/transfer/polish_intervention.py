"""Isolate local and global movement in the preregistered Polish follow-up counterfactual."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from transfer import panel, condition, as_snapshot, bus_output, NATIVE_PIN

TARGETS = {230, 896, 1111, 1436, 1912}
NAME = "case2746wop"


def run():
    if panel.git(panel.PRODUCT,"rev-parse","HEAD") != panel.PIN or panel.git(panel.MP,"rev-parse","HEAD") != NATIVE_PIN:
        raise ValueError("Unexpected engine source")
    out=panel.OUT
    out.mkdir(parents=True,exist_ok=True)
    snap=out/"source.mat"
    panel.octave(NAME,"export",snap).check_returncode()
    base=panel.source(snap)
    result=[]
    with TemporaryDirectory() as tmp,panel.running_server(Path(tmp)/"trial.sqlite") as port:
        for treatment in ("original","max199","five_buses"):
            case,ref,_=condition(base,102,False)
            edits=[]
            for idx,gen in enumerate(case["gen"],1):
                if gen[7] <= 0: continue
                if treatment=="max199" and idx==199:
                    assert gen[0]==896 and gen[3]==45
                    edits.append([idx,int(gen[0]),gen[4],gen[3],gen[4],1e7])
                    gen[3]=1e7
                elif treatment=="five_buses" and int(gen[0]) in TARGETS:
                    edits.append([idx,int(gen[0]),gen[4],gen[3],-1e7,1e7])
                    gen[4],gen[3]=-1e7,1e7
            dest=out/treatment
            dest.mkdir(exist_ok=True)
            source=dest/"condition.mat"
            as_snapshot(source,case)
            assert panel.source(source)==case
            assert int(case["branch"][2982][0])==897 and int(case["branch"][2982][1])==896
            panel.dump(dest/"input.json",case)
            trial={"treatment":treatment,"source_rows":[{"row":i,"bus":b,"old_qmin":lo,"old_qmax":hi,"new_qmin":nlo,"new_qmax":nhi} for i,b,lo,hi,nlo,nhi in edits],"cells":[]}
            states=[]
            for engine in ("matpower","powergrid"):
                cell,state=panel.evaluate(port,NAME,"qlim",engine,case,source,dest/engine)
                if state:
                    cell["state_sha256"]=panel.sha(panel.encode(state))
                    cell["original_reference"]=bus_output(state,case,ref)
                    cell["bus896"]=bus_output(state,case,896)
                    cell["row2983_to_q_mvar"]=state["branch_to_mva"][2982][1]
                    if engine=="matpower":
                        cell["native_trace"]=state["native_trace"]
                        cell["native_transcript_sha256"]=panel.sha((dest/"matpower.native.json.trace.txt").read_bytes())
                trial["cells"].append(cell)
                states.append(state)
            if all(s is not None for s in states):
                native,power=states
                online={int(g[0]) for g in case["gen"] if g[7]>0}
                mp={int(b[0]) for i,b in enumerate(case["bus"]) if b[1]==2 and int(b[0]) in online and native["final_bus_types"][i]==1}
                pg=set(power["reactive_limited_bus_ids"])
                trial.update(pair=panel.compare(case,*states),matched_limited=len(mp&pg),matpower_only=sorted(mp-pg),powergrid_only=sorted(pg-mp),
                             row2983_q_gap_mvar=abs(native["branch_to_mva"][2982][1]-power["branch_to_mva"][2982][1]))
            result.append(trial)
    a,b,c=result
    scores={"baseline_states_match_polish_ledger":None,
            "B_reduces_row2983_gap_at_least_80_percent":None,"C_below_both_registered_cutoffs":None}
    prior=json.loads((Path(__file__).parent/"polish-ledger.json").read_bytes())
    rawcells=next(s for s in prior["strata"] if s["metadata"]["load_percent"]==102)["cells"]
    old={r["engine"]:r.get("state_sha256") for r in rawcells if r["treatment"]=="original_qlim"}
    scores["baseline_states_match_polish_ledger"]=old=={r["engine"]:r.get("state_sha256") for r in a["cells"]}
    if "pair" in a and "pair" in b:
        scores["B_reduces_row2983_gap_at_least_80_percent"]=b["row2983_q_gap_mvar"]<=0.2*a["row2983_q_gap_mvar"]
    if "pair" in c:scores["C_below_both_registered_cutoffs"]=not c["pair"]["material"]
    outdata={"case":NAME,"load_percent":102,"predictions":scores,"conditions":result}
    panel.dump(out/"intervention.json",outdata)
    print("POLISH_INTERVENTION "+json.dumps(outdata,allow_nan=False))


if __name__=="__main__":
    run()
