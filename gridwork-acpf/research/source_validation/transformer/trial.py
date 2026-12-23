"""Compare native metered transformer terminal readings with the original independent source oracle."""
from copy import deepcopy
import itertools
import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import loadmat

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"native"))
import run_panel as native
from transformer import prepare, install, include_meters


def fixture(order,tap,shift,b):
    kv=(33,132) if order=="lh" else (132,33)
    return {"version":"2","baseMVA":100.,
            "bus":[[7,3,0,0,0,0,1,1.03,0,kv[0],1,1.15,.85],
                   [23,1,17,4,0,0,1,1.,0,kv[1],1,1.15,.85]],
            "gen":[[7,0,0,500,-500,1.03,100,1,500,-500]],
            "branch":[[7,23,.015,.15,b,100,100,100,tap,shift,1,-40,70]]}


def treatment(case, arm):
    if arm=="stock":
        return case,{"shunts":[],"flipped_rows":[]}
    inp,plan=prepare(case)
    if arm=="candidate":
        return inp,plan
    if arm=="series_only":
        flipped=set(plan["flipped_rows"])
        for i,(original,row) in enumerate(zip(case["branch"],inp["branch"]),1):
            row[4]=original[4]/(original[8] or 1.)**2 if i in flipped else original[4]
        return inp,{**plan,"shunts":[]}
    if arm=="charging_only":
        inp=deepcopy(case)
        for spec in plan["shunts"]:
            inp["branch"][spec["row"]-1][4]=0.
        return inp,{**plan,"flipped_rows":[]}
    raise ValueError("unknown experimental arm")


def runarm(name,case,arm,port,source_start):
    if arm=="matpower":
        st=native.matpower_state(name,case)
        plan={"shunts":[],"flipped_rows":[]}; readings=[]
    else:
        inp,plan=treatment(case,arm)
        ppc={**inp,**{k:np.array(inp[k],dtype=float,copy=True) for k in native.FIELDS}}
        net=native.from_ppc(ppc,f_hz=60,validate_conversion=False)
        meters=install(net,plan)
        initialization={"init":"flat"}
        if source_start:
            by_id={b[0]:b for b in case["bus"]}
            init=[by_id[i] for i in net.bus.index]
            initialization={"init":"auto","init_vm_pu":np.array([b[7] for b in init]),"init_va_degree":np.array([b[8] for b in init])}
        native.pp.runpp(net,algorithm="nr",calculate_voltage_angles=True,numba=False,lightsim2grid=False,
                        trafo_model="pi",enforce_q_lims=False,max_iteration=50,tolerance_mva=1e-9,**initialization)
        st,_=native.project(case,net)
        st,readings=include_meters(net,st,meters)
    observed=native.terminal_array(st)
    predicted=native.source_terminals(case,st)
    allrows=list(range(1,len(predicted)+1))
    worst=native.extreme(case,allrows,predicted,observed)
    clean=native.json_observations(st,[])
    result={"status":"assessed","max_own_state":worst,"branch_rows_above_1e_6_pu":
            (np.flatnonzero(np.max(abs(observed-predicted),axis=1)>1e-6*case["baseMVA"])+1).tolist(),
            "native_shunts":readings,"flipped_rows":plan["flipped_rows"],
            **native.post(port,case,clean,name+"-"+arm)}
    return result,st


def main():
    summary=[]
    studies=[]
    for name in native.PANEL:
        source=loadmat(native.OUT/(name+"-source.mat"),simplify_cells=True)["mpc"]
        studies.append((name,native.source_case(source),True))
    factors=list(itertools.product(("hl","lh"),(.93,1.08),(-9,13),(-.07,.11)))
    factors.extend([("hl",0,13,.11),("lh",0,-9,-.07),("hl",1.08,0,0),("lh",.93,0,0)])
    for i,params in enumerate(factors):
        studies.append((f"fixture-{i+1:02d}",fixture(*params),False))
    with tempfile.TemporaryDirectory() as tmp, native.running_server(Path(tmp)/"audit.sqlite") as port:
        for name,case,real in studies:
            r={"name":name,"buses":len(case["bus"]),"branches":len(case["branch"]),
               "design":"public_case" if real else "constructed","run":{}}
            if not real:
                r["fixture"]=case
            states={}
            arms=["stock","candidate","series_only","charging_only"]
            if real:
                arms.insert(0,"matpower")
            for arm in arms:
                try:
                    res,state=runarm(name,case,arm,port,source_start=(name=="case1888rte"))
                    r["run"][arm]=res; states[arm]=state
                except Exception as exc:
                    r["run"][arm]={"status":"unavailable","type":type(exc).__name__,"reason":str(exc)}
            if "matpower" in states:
                for arm in ("stock","candidate","series_only","charging_only"):
                    if arm in states:
                        r["run"][arm]["versus_matpower"]=native.between(case,{"eligible":[]},states["matpower"],states[arm])
            summary.append(r)
            print(name,[(k,v.get("decision",v.get("type")),v.get("max_own_state",{}).get("abs_delta")) for k,v in r["run"].items()],flush=True)
    native.save(native.OUT/"transformer-ledger.json",{"cases":summary,"fixture_factors":factors,
                "pandapower":native.metadata.version("pandapower"),"pypower":native.metadata.version("PYPOWER"),
                "commit":os.environ["GITHUB_SHA"]})


if __name__=="__main__":
    main()
