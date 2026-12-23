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
    if len(buses)!=len(case["bus"]) or any(type(k) not in (int,float) or not isfinite(k) or k<1 or k!=int(k) for k in buses):
        raise ValueError("expected unique positive integer bus IDs")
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
        if f==t:
            raise ValueError(f"unresolvable transformer terminal identity at row {i+1}")
        tap=ratio or 1.
        kvf,kvt=buses[f][9],buses[t][9]
        if min(kvf,kvt)<=0 or not all(isfinite(x) for x in (kvf,kvt)):
            raise ValueError(f"missing nominal voltage for transformer row {i+1}")
        if row[4]!=0:
            # The shunts are rated at 1 pu on the original source buses.
            for side,bus,scale in (("from",f,1/tap**2),("to",t,1.)):
                shunts.append({"row":i+1,"side":side,"bus":int(bus),
                               "q_mvar_at_1pu":-base*row[4]*scale/2,"source_from":int(f),"source_to":int(t)})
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


MANIFEST_KEY = "_powergrid_source_charging_meters_v1"
METER_FIELDS = ("row","side","bus","source_from","source_to","q_mvar_at_1pu","index","native_transformer")


def meter_identity(meter):
    return tuple(meter[k] for k in METER_FIELDS)


def install(net, plan):
    """Attach individually metered native devices. Use the same net for solve and projection."""
    import pandapower as pp
    if MANIFEST_KEY in net:
        raise ValueError("source meter plan is already installed on this network")
    # A failed install leaves this net ineligible for a retry, preventing double charging.
    net[MANIFEST_KEY]=None
    meters=[]
    for spec in plan["shunts"]:
        bus=spec["bus"]
        native=net._from_ppc_lookups["branch"].loc[spec["row"]-1]
        if str(native.element_type)!="trafo":
            raise ValueError("cannot bind source row to a native transformer; create a fresh net")
        idx=pp.create_shunt(net,bus=bus,q_mvar=spec["q_mvar_at_1pu"],p_mw=0.,
                            vn_kv=float(net.bus.at[bus,"vn_kv"]),
                            name=f"source branch {spec['row']} {spec['side']} charging")
        meters.append({**spec,"index":int(idx),"native_transformer":int(native.element)})
    net[MANIFEST_KEY]=tuple(meter_identity(m) for m in meters)
    return meters


def include_meters(net, state, meters):
    """Project native series readings plus native solved shunt readings onto the source boundary."""
    if not net.converged or state.get("converged") is not True:
        raise ValueError("a converged native net and state are required")
    if net.get(MANIFEST_KEY) is None or sorted(meter_identity(m) for m in meters)!=sorted(net[MANIFEST_KEY]):
        raise ValueError("incomplete or changed native meter list")
    n=len(net._from_ppc_lookups["branch"])
    if any(len(state.get(k,()))!=n for k in ("branch_from_mva","branch_to_mva")):
        raise ValueError("state does not span the native source branches")
    result={**state,"branch_from_mva":deepcopy(state["branch_from_mva"]),
                    "branch_to_mva":deepcopy(state["branch_to_mva"])}
    readings=[]
    seen=set()
    for m in meters:
        idx=m["index"]; key=(m["row"],m["side"])
        if not 1<=m["row"]<=n or m["side"] not in ("from","to"):
            raise ValueError("unknown source row or side")
        if idx in seen or key in seen:
            raise ValueError("duplicate native meter identity")
        seen.update((idx,key))
        element=net.shunt.loc[idx]
        expected_name=f"source branch {m['row']} {m['side']} charging"
        if (int(element.bus)!=m["bus"] or not element.in_service or float(element.q_mvar)!=m["q_mvar_at_1pu"]
                or float(element.p_mw)!=0. or int(element.step)!=1 or float(element.vn_kv)!=float(net.bus.at[m["bus"],"vn_kv"])
                or element["name"]!=expected_name or bool(element.get("step_dependency_table", False))):
            raise ValueError("native shunt no longer matches the source placement")
        lookup=net._from_ppc_lookups["branch"].loc[m["row"]-1]
        if str(lookup.element_type)!="trafo" or int(lookup.element)!=m["native_transformer"]:
            raise ValueError("a metered source transformer maps to a different element")
        native_id=int(lookup.element)
        tr=net.trafo.loc[native_id]
        if not tr.in_service or {int(tr.hv_bus),int(tr.lv_bus)}!={m["source_from"],m["source_to"]}:
            raise ValueError("source transformer endpoints or status changed")
        series_side="hv" if tr.hv_bus==m["bus"] else "lv"
        source_reading=state["branch_"+m["side"]+"_mva"][m["row"]-1]
        if any(float(net.res_trafo.at[native_id,f"{key}_{series_side}_{unit}"])!=value
               for key,unit,value in zip(("p","q"),("mw","mvar"),source_reading)):
            raise ValueError("supplied state differs from the native series reading")
        p,q=(float(net.res_shunt.at[idx,k]) for k in ("p_mw","q_mvar"))
        if not all(map(isfinite,(p,q))):
            raise ValueError("native shunt result unavailable")
        old=result["branch_"+m["side"]+"_mva"][m["row"]-1]
        old[0]+=p
        old[1]+=q
        readings.append({**m,"native_p_mw":p,"native_q_mvar":q})
    return result,readings
