"""Measure native pandapower 3.5.6 current operators before running AC power flow."""
import argparse
import cmath
import json
import sys
from pathlib import Path

import numpy as np
from pandapower.converter.pypower.to_ppc import to_ppc
from pandapower.pypower.makeYbus import makeYbus
from pandapower.pd2ppc import _pd2ppc

from operators import assess, currents, make_plan, model, observations, probes, require

HERE=Path(__file__).resolve().parent
if not (HERE/"measure.py").exists():
    grid=HERE.parents[2]
    sys.path[:0]=[str(grid/"research/source_validation/transformer"),str(grid/"research/adapter_revision_trial/upstream")]
from measure import from_ppc, pp, project
from transformer import include_meters, install, prepare


def compile_native(net):
    # to_ppc triggers the pinned pi-model compiler without Newton iterations. The full
    # native ppc retains external rows including out-of-service devices and asymmetries.
    to_ppc(net,calculate_voltage_angles=True,trafo_model="pi",init="flat",mode="pf")
    # The public exporter trims asymmetric native columns. Recompile using the
    # same initialized options to obtain the untrimmed engine matrices.
    compiled,_=_pd2ppc(net)
    return compiled["bus"].copy(),compiled["branch"].copy()


def native_model(case,arm):
    ids,graph,rows=model(case)
    if arm=="stock":
        source,plan=case,{"shunts":[],"flipped_rows":[]}
    elif arm=="metered":
        source,plan=prepare(case)
    else:
        raise ValueError("unexpected trial arm")
    base=case["baseMVA"]
    inp={"version":"2","baseMVA":base,**{k:np.array(source[k],dtype=float) for k in ("bus","gen","branch")}}
    net=from_ppc(inp,f_hz=60,validate_conversion=False)
    meters=install(net,plan)
    buses,branches=compile_native(net)
    native_ids={i:int(net._pd2ppc_lookups["bus"][i]) for i in ids}
    require(set(native_ids.values())==set(range(len(buses))),"native bus fusion, omission or auxiliary node")
    _,yf,yt=makeYbus(base,buses,branches)
    maps=[]; used=set()
    for i,(f,t,_) in enumerate(rows):
        source_element=net._from_ppc_lookups["branch"].loc[i]
        key=str(source_element.element_type); idx=int(source_element.element)
        require(key in ("line","trafo","impedance"),"unsupported native element")
        offset,stop=net._pd2ppc_lookups["branch"][key]
        row=offset+net[key].index.get_loc(idx)
        require(row<stop and row not in used,"ambiguous native branch row")
        used.add(row)
        ends=tuple(int(v.real) for v in branches[row,:2])
        orig=(native_ids[f],native_ids[t])
        require(ends==orig or ends==orig[::-1],"native branch endpoint mismatch")
        maps.append((row,ends!=orig))
    require(used==set(range(len(branches))),"unidentified native branch")

    # Isolate the actual assembled native admittance of each source-associated meter.
    # Recompile with each native shunt switched off; other node or branch changes abstain.
    terms=[]
    for m in meters:
        idx=m["index"]
        net.shunt.at[idx,"in_service"]=False
        try:
            alt_bus,alt_br=compile_native(net)
        finally:
            net.shunt.at[idx,"in_service"]=True
        require(np.array_equal(alt_br,branches,equal_nan=True),"meter affected a series element")
        effect=(buses[:,4]-alt_bus[:,4]+1j*(buses[:,5]-alt_bus[:,5]))/base
        b=native_ids[m["bus"]]
        require(max(abs(np.delete(effect,b)),default=0)<1e-12,"meter affected another bus")
        terms.append((m["row"]-1,int(m["side"]=="to"),m["bus"],complex(effect[b])))
    if meters:
        final_b,final_br=compile_native(net)
        require(np.array_equal(buses,final_b,equal_nan=True) and np.array_equal(branches,final_br,equal_nan=True),
                "native compile did not restore the measured model")

    def evaluate(v):
        arr=np.zeros(len(buses),complex)
        for i in ids:
            arr[native_ids[i]]=v[i]
        a,b=yf@arr,yt@arr
        result=[[b[r],a[r]] if swap else [a[r],b[r]] for r,swap in maps]
        for i,side,bus,admittance in terms:
            result[i][side]+=admittance*v[bus]
        return result

    direct=[]
    for (f,t,_),(r,swap) in zip(rows,maps):
        u,v=(yt,yf) if swap else (yf,yt)
        direct.append([complex(u[r,native_ids[f]]),complex(u[r,native_ids[t]]),
                       complex(v[r,native_ids[f]]),complex(v[r,native_ids[t]])])
    for i,side,_,shunt in terms:
        direct[i][3 if side else 0]+=shunt
    return net,meters,evaluate,direct


def measure(case,arm,solve=False,source_start=False):
    net,meters,evaluate,direct=native_model(case,arm)
    ids,graph,rows=model(case)
    _,vs=probes(ids,graph)
    plan=make_plan(case)
    obs=observations(plan,[evaluate(v) for v in vs])
    report,recovered=assess(case,obs)
    report["arm"]=arm
    report["meter_count"]=len(meters)
    report["native_direct_vs_recovered_pu"]=max(abs(x-y) for (_,_,co),di in zip(recovered,direct) for x,y in zip(co,di))
    report["native_direct_mismatched_rows"]=sum(max(abs(a-b) for a,b in zip(co,di))>1e-8 for (_,_,co),di in zip(rows,direct))
    if solve:
        try:
            init={"init":"flat"}
            if source_start:
                buses={b[0]:b for b in case["bus"]}
                init={"init":"auto","init_vm_pu":np.array([buses[i][7] for i in net.bus.index]),
                      "init_va_degree":np.array([buses[i][8] for i in net.bus.index])}
            pp.runpp(net,algorithm="nr",calculate_voltage_angles=True,numba=False,lightsim2grid=False,
                     trafo_model="pi",enforce_q_lims=False,max_iteration=50,tolerance_mva=1e-9,**init)
            state,_=project(case,net)
            state,_=include_meters(net,state,meters)
            v={i:cmath.rect(m,np.deg2rad(a)) for i,m,a in zip(state["bus_ids"],state["vm_pu"],state["va_deg"])}
            estimated=currents(recovered,v)
            source_i=currents(rows,v)
            worst=0.; source_error=0.
            for i,(f,t,_) in enumerate(rows):
                for j,(bus,field) in enumerate(((f,"branch_from_mva"),(t,"branch_to_mva"))):
                    measured=complex(*state[field][i])
                    scale=case["baseMVA"]*v[bus]
                    worst=max(worst,abs(measured-scale*estimated[i][j].conjugate()))
                    source_error=max(source_error,abs(measured-scale*source_i[i][j].conjugate()))
            report["separate_solved_run"]={"status":"converged","operator_vs_native_max_mva":worst,
                        "source_vs_native_max_mva":source_error,"max_vm_pu":max(map(abs,v.values()))}
        except pp.LoadflowNotConverged:
            report["separate_solved_run"]={"status":"nonconvergent"}
    return report,obs


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("case",type=Path)
    p.add_argument("--arm",choices=("stock","metered"),required=True)
    p.add_argument("--check-solved",action="store_true")
    p.add_argument("--source-start",action="store_true")
    p.add_argument("--observations",type=Path)
    args=p.parse_args()
    case=json.loads(args.case.read_text(encoding="utf-8"))
    report,obs=measure(case,args.arm,args.check_solved,args.source_start)
    if args.observations:
        with args.observations.open("x",encoding="utf-8") as fp:
            json.dump(obs,fp,allow_nan=False)
    print(json.dumps(report,indent=2,allow_nan=False))
