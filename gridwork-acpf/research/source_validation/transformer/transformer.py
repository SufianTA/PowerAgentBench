"""Opt-in fixed-topology adapter for balanced AC PF using native pandapower transformer and shunt meters."""
from copy import deepcopy
from math import isfinite


def prepare(case):
    """Map original transformer rows to HV-first series two-ports plus separately metered charging."""
    if str(case.get("version"))!="2" or set(case)-{"version","baseMVA","bus","gen","branch","gencost","areas","bus_name","genfuel","gentype"}:
        raise ValueError("expected standard MATPOWER v2 balanced-AC input")
    base=case["baseMVA"]
    if not isfinite(base) or base<=0:
        raise ValueError("baseMVA must be positive and finite")
    buses={b[0]:b for b in case["bus"]}
    if len(buses)!=len(case["bus"]):
        raise ValueError("repeated bus ID")
    result=deepcopy(case)
    shunts=[]
    flipped=[]
    for i,row in enumerate(result["branch"]):
        if len(row)!=13 or not all(isfinite(x) for x in row) or row[10] not in (0,1):
            raise ValueError(f"expected a finite, unsolved standard branch at row {i+1}")
        f,t=row[:2]
        if f not in buses or t not in buses:
            raise ValueError(f"missing bus at row {i+1}")
        if not row[10]:
            continue
        ratio,angle=row[8:10]
        if ratio<0:
            raise ValueError(f"negative tap ratio at row {i+1}")
        if ratio in (0,1) and angle==0:
            continue
        tap=ratio or 1.
        kvf,kvt=buses[f][9],buses[t][9]
        if min(kvf,kvt)<=0 or not all(isfinite(x) for x in (kvf,kvt)):
            raise ValueError(f"missing nominal voltage for transformer row {i+1}")
        if row[4]!=0:
            # The shunts are rated at 1 pu on the original source buses.
            for side,bus,scale in (("from",f,1/tap**2),("to",t,1.)):
                shunts.append({"row":i+1,"side":side,"bus":int(bus),
                               "q_mvar_at_1pu":-base*row[4]*scale/2})
            row[4]=0.
        row[8]=tap
        if kvf<kvt:
            row[0],row[1]=t,f
            row[2]*=tap**2
            row[3]*=tap**2
            row[8]=1./tap
            row[9]=-angle
            row[11],row[12]=-row[12],-row[11]
            flipped.append(i+1)
    return result,{"flipped_rows":flipped,"shunts":shunts}


def install(net, plan):
    """Attach individually metered native devices. Use the same net for solve and projection."""
    import pandapower as pp
    meters=[]
    for spec in plan["shunts"]:
        bus=spec["bus"]
        idx=pp.create_shunt(net,bus=bus,q_mvar=spec["q_mvar_at_1pu"],p_mw=0.,
                            vn_kv=float(net.bus.at[bus,"vn_kv"]),
                            name=f"source branch {spec['row']} {spec['side']} charging")
        meters.append({**spec,"index":int(idx)})
    return meters


def include_meters(net, state, meters):
    """Project native series readings plus native solved shunt readings onto the source boundary."""
    if not net.converged or state.get("converged") is not True:
        raise ValueError("a converged native net and state are required")
    result={**state,"branch_from_mva":deepcopy(state["branch_from_mva"]),
                    "branch_to_mva":deepcopy(state["branch_to_mva"])}
    readings=[]
    seen=set()
    for m in meters:
        idx=m["index"]; key=(m["row"],m["side"])
        if idx in seen or key in seen:
            raise ValueError("duplicate native meter identity")
        seen.update((idx,key))
        element=net.shunt.loc[idx]
        if int(element.bus)!=m["bus"] or not element.in_service or float(element.q_mvar)!=m["q_mvar_at_1pu"]:
            raise ValueError("native shunt no longer matches the source placement")
        p,q=(float(net.res_shunt.at[idx,k]) for k in ("p_mw","q_mvar"))
        if not all(map(isfinite,(p,q))):
            raise ValueError("native shunt result unavailable")
        old=result["branch_"+m["side"]+"_mva"][m["row"]-1]
        old[0]+=p
        old[1]+=q
        readings.append({**m,"native_p_mw":p,"native_q_mvar":q})
    return result,readings
