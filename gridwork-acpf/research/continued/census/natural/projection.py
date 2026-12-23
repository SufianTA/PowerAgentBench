"""Four diagnostic import builds on the two retained natural reference solutions."""
from collections import Counter
import hashlib
import inspect
import json
import os
from pathlib import Path
import sys

import numpy as np
from scipy.io import loadmat

from study import OUT, HERE, file
sys.path.insert(0, os.environ["PROJECTOR_DIR"])
from measure import from_ppc, pp, project


def summarize_gap(left, right):
    x, y = np.asarray(left), np.asarray(right)
    if x.shape != y.shape:
        raise ValueError("Unaligned results")
    ok = np.isfinite(x) & np.isfinite(y)
    values = np.where(ok, np.abs(x-y), -1)
    return {"finite_components":int(ok.sum()), "total_components":int(ok.size),
            "max_finite_gap":float(values.max()) if ok.any() else None,
            "max_index_zero_based":list(map(int,np.unravel_index(np.argmax(values),values.shape))) if ok.any() else None}


def mapping(case, net):
    look = net._from_ppc_lookups["branch"]
    if list(look.index) != list(range(len(case["branch"]))):
        raise ValueError("Unexpected branch source row labels")
    mismatches = []
    for kind, part in look.groupby("element_type"):
        devices = net[str(kind)].loc[part["element"].astype(int)]
        ids = np.array(part.index)
        source = case["branch"][ids,10] > 0
        actual = devices["in_service"].astype(bool).to_numpy()
        for relative in np.flatnonzero(source != actual):
            i = int(ids[relative])
            mismatches.append({"row_1based":i+1,"kind":str(kind),"source_online":bool(source[relative]),
                               "native_online":bool(actual[relative])})
    return sorted(mismatches,key=lambda r:r["row_1based"])


def run(name, arm):
    raw=loadmat(file(name,"source.mat"),simplify_cells=True)["mpc"]
    ref=loadmat(file(name,"ref.mat"))
    case={"version":"2","baseMVA":float(raw["baseMVA"]),**{k:np.atleast_2d(raw[k]) for k in ("bus","gen","branch")}}
    result={"arm":arm,"converter_sha256":hashlib.sha256(Path(inspect.getfile(from_ppc)).read_bytes()).hexdigest(),
            "status":"unavailable","stage":"convert"}
    try:
        net=from_ppc(case,f_hz=60,validate_conversion=False)
        failures=mapping(case,net)
        result["mismatch_counts"]=dict(Counter(v["kind"] for v in failures))
        result["branch_service_mismatches"]=failures
        bus={int(b[0]):b for b in case["bus"]}
        ordered=[bus[i] for i in net.bus.index]
        result["stage"]="solve"
        pp.runpp(net, algorithm="nr", init="auto", init_vm_pu=np.array([b[7] for b in ordered]),
                 init_va_degree=np.array([b[8] for b in ordered]), calculate_voltage_angles=True, trafo_model="pi",
                 numba=False, lightsim2grid=False, enforce_q_lims=False,max_iteration=50,tolerance_mva=1e-9)
        ids=case["bus"][:,0].astype(int)
        assert np.array_equal(ids,ref["bus_result"][:,0]) and np.array_equal(case["branch"][:,:2],ref["branch_result"][:,:2])
        vm=net.res_bus.loc[ids,"vm_pu"].to_numpy()
        result["voltage_pu"]=summarize_gap(vm,ref["bus_result"][:,7])
        result["stage"]="project"
        model={k:(v.tolist() if isinstance(v,np.ndarray) else v) for k,v in case.items()}
        state,_=project(model,net)
        assert state["bus_ids"]==ids.tolist()
        power=np.column_stack([state["branch_from_mva"],state["branch_to_mva"]])/case["baseMVA"]
        result["terminal_pu"]=summarize_gap(power,ref["branch_result"][:,13:17]/case["baseMVA"])
        result.update(status="assessed",stage="complete")
    except Exception as exc:
        result["reason"]=f"{type(exc).__name__}: {exc}"
    return result


def synthetic(kind, enabled):
    voltage2=110 if kind=="line" else 33
    case={"version":"2","baseMVA":100.,
          "bus":np.array([[1,3,0,0,0,0,1,1,0,110,1,1.1,.9],[2,1,25,10,0,0,1,1,0,voltage2,1,1.1,.9]],float),
          "gen":np.array([[1,0,0,200,-200,1,100,1,250,-250]],float)}
    backup=[1,2,.02,.18,0,100,100,100,1,0,1,-360,360]
    test=[1,2,.01,.15,0,100,100,100,1.025 if kind=="trafo" else 0,0,1 if enabled else 0,-360,360]
    case["branch"]=np.array([backup] if enabled is None else [backup,test],float)
    net=from_ppc(case,f_hz=60, validate_conversion=False)
    pp.runpp(net, algorithm="nr", init="flat", calculate_voltage_angles=True, trafo_model="pi",
             numba=False, lightsim2grid=False, enforce_q_lims=False,tolerance_mva=1e-9,max_iteration=50)
    out={"load_vm_pu":float(net.res_bus.at[2,"vm_pu"])}
    if enabled is not None:
        r=net._from_ppc_lookups["branch"].loc[1]
        k=str(r.element_type); ix=int(r.element)
        assert k==kind
        sides=("hv","lv") if k=="trafo" else ("from","to")
        out.update(kind=k,native_online=bool(net[k].at[ix,"in_service"]),
                   terminal_mw_mvar=[float(net["res_"+k].at[ix,q+"_"+side+"_"+unit])
                                      for side in sides for q,unit in (("p","mw"),("q","mvar"))])
    return out


def main(arm):
    branch_fix=arm in ("branch","both")
    small={}
    for kind in ("line","trafo","impedance"):
        results={key:synthetic(kind,enabled) for key,enabled in (("online",True),("offline",False),("removed",None))}
        on,off,removed=(results[k] for k in ("online","offline","removed"))
        assert on["native_online"] and max(map(abs,on["terminal_mw_mvar"]))>1
        if kind=="line" or branch_fix:
            assert not off["native_online"] and max(map(abs,off["terminal_mw_mvar"]))<1e-8
            assert abs(off["load_vm_pu"]-removed["load_vm_pu"])<1e-9
        else:
            assert off["native_online"] and abs(off["load_vm_pu"]-on["load_vm_pu"])<1e-9
            assert abs(off["load_vm_pu"]-removed["load_vm_pu"])>1e-5
        small[kind]=results
    sources=("pglib_opf_case2736sp_k","pglib_opf_case7336_epigrids")
    out={"arm":arm,"synthetic":small,"public":{name:run(name,arm) for name in sources}}
    (OUT/("service-"+arm+".json")).write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main(sys.argv[1])
