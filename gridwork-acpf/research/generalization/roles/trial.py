"""Record original bus control, native device mappings and terminal agreement by input row."""
import argparse
import hashlib
import inspect
import json
import os
from pathlib import Path
import sys

import numpy as np
from scipy.io import loadmat

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[2]/"research/adapter_revision_trial/upstream"))
from measure import from_ppc,pp,project


def compare(name,case,reference):
    raw={**case,**{k:np.array(case[k],dtype=float) for k in ("bus","branch","gen")}}
    net=from_ppc(raw,f_hz=60,validate_conversion=False)
    mapping=[]
    for i,g in enumerate(case["gen"]):
        info=net._from_ppc_lookups["gen"].loc[i]
        kind,idx=str(info.element_type),int(info.element)
        el=net[kind].loc[idx]
        assert int(el.bus)==int(g[0]) and bool(el.in_service)==bool(g[7]),"service flag or source identity mismatch"
        if (len(case["bus"])<10 or (name=="case1888rte" and int(el.bus) in (817,973))):
            mapping.append({"source_row":i+1,"bus":int(el.bus),"source_online":bool(g[7]),"element":kind,
                            "native_online":bool(el.in_service),"target":float(el.vm_pu) if kind in ("gen","ext_grid") else None})
    record={"name":name,"mapping":mapping,"matpower_converged":bool(reference["ok"].item())}
    assert record["matpower_converged"]
    # Archive source-start initialization on the French model, flat start on the miniature grid.
    opts={"init":"flat"}
    if name=="case1888rte" or name.startswith("pglib_"):
        b={r[0]:r for r in case["bus"]}
        opts={"init":"auto","init_vm_pu":np.array([b[i][7] for i in net.bus.index]),
              "init_va_degree":np.array([b[i][8] for i in net.bus.index])}
    try:
        pp.runpp(net,algorithm="nr",calculate_voltage_angles=True,trafo_model="pi",numba=False,
                 lightsim2grid=False,enforce_q_lims=False,tolerance_mva=1e-9,max_iteration=50,**opts)
    except Exception as exc:
        record.update(status="unavailable",reason=type(exc).__name__+": "+str(exc))
        return record
    state,_=project(case,net)
    vm=np.array(state["vm_pu"]); ref_vm=reference["bus"][:,7]
    assert np.array_equal(state["bus_ids"],reference["bus"][:,0])
    power=np.column_stack((state["branch_from_mva"],state["branch_to_mva"]))
    mismatch=abs(power-reference["branch"][:,13:17])
    where=np.unravel_index(mismatch.argmax(),mismatch.shape)
    record.update(status="converged",max_vm_gap_pu=float(max(abs(vm-ref_vm))),
                  max_terminal_component_gap=float(mismatch[where]),terminal_row=int(where[0])+1,
                  quantity=("from_P_MW","from_Q_MVAr","to_P_MW","to_Q_MVAr")[where[1]])
    if len(case["bus"])<10:
        record.update(native_vm=vm.tolist(),matpower_vm=ref_vm.tolist(),
                      native_terminals=power.tolist(),matpower_terminals=reference["branch"][:,13:17].tolist())
    return record


def run(folder):
    measured=[]
    for name in (folder/"names.txt").read_text().split():
        if name.startswith("pglib_"):
            mpc=loadmat(folder/(name+".mat"),simplify_cells=True)["mpc"]
            case={"version":"2","baseMVA":float(mpc["baseMVA"]),
                  **{k:np.atleast_2d(mpc[k]).tolist() for k in ("bus","gen","branch")}}
            source=json.dumps(case,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
        else:
            source=(folder/(name+".json")).read_bytes()
        row=compare(name,json.loads(source),loadmat(folder/(name+"-ref.mat")))
        row["input_sha256"]=hashlib.sha256(source).hexdigest()
        measured.append(row)
        print(name,row["status"],row.get("max_terminal_component_gap"),flush=True)
    return {"upstream_commit":os.environ["UPSTREAM_REV"],"arm":os.environ["TEST_ARM"],
            "converter_sha256":hashlib.sha256(Path(inspect.getfile(from_ppc)).read_bytes()).hexdigest(),
            "pandapower":pp.__version__,"records":measured}


if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("folder",type=Path);a.add_argument("output",type=Path)
    args=a.parse_args()
    result=run(args.folder)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
