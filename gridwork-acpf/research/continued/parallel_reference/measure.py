"""Run the registered four AC conditions and retain each observed original-source state."""

from contextlib import nullcontext
from unittest.mock import patch
import base64
import gzip
import hashlib
import inspect
import json
import math
import os
from pathlib import Path
import sys

import numpy as np
from scipy.io import loadmat

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "transfer"))
from transfer import canonical_case, encode, from_ppc, pp, project, sha
from parallel_reference import UnsupportedCase, prepare, prepare_parallel
from reference_endpoints import analyze


def source_state(bus, branches, gen, rows):
    order = np.argsort(rows)
    assert np.array_equal(np.array(rows)[order],np.arange(1,len(rows)+1))
    return {"bus_ids": bus[:,0].astype(int).tolist(), "vm": bus[:,7].tolist(), "va": bus[:,8].tolist(),
            "branches": branches[:,:2].astype(int).tolist(), "terminal": branches[:,13:17].tolist(),
            "gen_bus": gen[order,0].astype(int).tolist(), "gen": gen[order,1:3].tolist()}


def run(case, rows, profile, arm):
    stage = "prepare"
    reference_history=[]
    try:
        adapter = prepare_parallel(case,enforce_q_limits=bool(profile)) if arm == "parallel" else None
        eff = adapter.case if adapter else case
        raw = {k:np.array(v, dtype=float, copy=True) if k in ("bus","gen","branch","gencost") else v
               for k,v in eff.items()}
        stage = "convert"
        net = from_ppc(raw,f_hz=60,validate_conversion=False)
        starts = {int(b[0]):b[7:9] for b in eff["bus"]}
        stage = "solve"
        from pandapower.pf import run_newton_raphson_pf as nr
        native_projection = nr.ppci_to_pfsoln
        def observe(*args, **kwargs):
            bus,gen,branch=native_projection(*args, **kwargs)
            ref_ids=bus[bus[:,1]==3,0]
            if len(ref_ids)!=1:
                raise UnsupportedCase("native limit stage lacks one reference")
            regs=gen[(gen[:,0]==ref_ids[0]) & (gen[:,7]>0)]
            if len(regs)!=1:
                raise UnsupportedCase("cannot attribute native reference-stage Q uniquely")
            reference_history.append(float(regs[0,2]))
            return bus,gen,branch
        traced=bool(profile and adapter)
        context=patch.object(nr,"ppci_to_pfsoln",side_effect=observe) if traced else nullcontext()
        with context:
            pp.runpp(net,algorithm="nr",calculate_voltage_angles=True,trafo_model="pi",numba=False,
                 lightsim2grid=False,enforce_q_lims=bool(profile),init="auto",
                 init_vm_pu=np.array([starts[int(i)][0] for i in net.bus.index]),
                 init_va_degree=np.array([starts[int(i)][1] for i in net.bus.index]),
                 max_iteration=50,tolerance_mva=1e-9)
        if not net.converged:
            raise ValueError("native solve did not converge")
        stage = "project"
        state,mapping = project(eff,net)
        generators = [g["mva"] for g in mapping["gen"]]
        active_slacks = net.ext_grid.loc[net.ext_grid.in_service, "bus"].tolist()
        if len(active_slacks) != 1:
            raise UnsupportedCase("requires one in-service native reference")
        if adapter:
            generators=adapter.source_results(generators,solved_reference_bus=int(active_slacks[0]),reference_q_stages=reference_history)
        source_bus=np.array(case["bus"])
        source_gen=np.array(case["gen"])
        source_branch=np.array(case["branch"])
        source_bus[:,7:9]=np.column_stack([state["vm_pu"],state["va_deg"]])
        source_gen[:,1:3]=np.array(generators)
        full_branches=np.column_stack([source_branch[:,:13],state["branch_from_mva"],state["branch_to_mva"]])
        return {"status":"assessed","state":source_state(source_bus, full_branches, source_gen, rows),
                "active_reference_bus":int(active_slacks[0]),"reference_q_stages":reference_history}
    except (UnsupportedCase,ValueError,RuntimeError,FloatingPointError,pp.LoadflowNotConverged) as exc:
        return {"status":"unavailable","stage":stage,"reason":f"{type(exc).__name__}: {exc}","reference_q_stages":reference_history}


def main():
    folder = Path(os.environ["STUDY_DIR"])
    roster=[]
    d={"schema":1,"runner":os.environ["GITHUB_SHA"],"run_id":os.environ["GITHUB_RUN_ID"],
       "matpower":os.environ["MATPOWER_REV"],"pandapower":os.environ["PANDA_REV"],"pglib":os.environ["PGLIB_REV"],
       "equivalent_sha256":sha(Path(inspect.getfile(prepare)).read_bytes()),
       "converter_sha256":sha(Path(inspect.getfile(from_ppc)).read_bytes()),
       "source_sha256":sha((Path(os.environ["PGLIB_DIR"])/"pglib_opf_case73_ieee_rts.m").read_bytes()),
       "observations":roster}
    for reverse in (0,1):
        m=loadmat(folder/f"input-{reverse}.mat",simplify_cells=True)
        case=canonical_case(m["mpc"])
        rows=np.array(m["source_rows"],dtype=int)
        try:
            prepare(case)
        except UnsupportedCase as err:
            assert "parallel reference" in str(err)
        else:
            raise AssertionError("original equivalent no longer abstains")
        d["base_mva"]=case["baseMVA"]
        ref,=[int(b[0]) for b in case["bus"] if b[1]==3]
        ref_rows=[i for i,g in enumerate(case["gen"]) if g[0]==ref and g[7]>0]
        d["ref_bus"]=ref
        d["ref_source_rows"]=[int(rows[i]) for i in ref_rows]
        d["reference_schedule_mw"]=[case["gen"][i][1] for i in ref_rows]
        d["reference_q_bounds"]=[[case["gen"][i][4],case["gen"][i][3]] for i in ref_rows]
        for profile in (0,1):
            dat=folder/f"{reverse}-{profile}-native-result.mat"
            if dat.exists():
                rr=loadmat(dat,simplify_cells=True)
                r=rr["r"]
                assert np.array_equal(rr["source_rows"],rows)
                assert np.array_equal(r["bus"][:,0],np.array(case["bus"])[:,0])
                assert np.array_equal(r["gen"][:,[0,7]],np.array(case["gen"])[:,[0,7]])
                assert np.array_equal(r["branch"][:,:2],np.array(case["branch"])[:,:2])
                ref_buses=r["bus"][r["bus"][:,1]==3,0].astype(int).tolist()
                native={"status":"assessed","active_reference_bus":ref_buses[0] if len(ref_buses)==1 else None,
                        "state":source_state(r["bus"],r["branch"],r["gen"],rows)}
            else:
                native=json.loads((folder/f"{reverse}-{profile}-native.json").read_bytes())
                assert native["status"]=="unavailable"
            for arm in ("matpower","direct","parallel"):
                result=native if arm=="matpower" else run(case,rows,profile,arm)
                result.update(arm=arm,reversed=reverse,limits=profile,input_hash=sha(encode(case)))
                roster.append(result)
    results=analyze(d)
    print(json.dumps(results))
    Path("endpoints.json").write_bytes((json.dumps(results,indent=2,allow_nan=False)+"\n").encode())
    data=gzip.compress(encode(d),mtime=0)
    Path("states.json.gz").write_bytes(data)
    dump=base64.b64encode(data).decode()
    for i in range(0,len(dump),2500):
        print("REFERENCE_DATA",i,dump[i:i+2500])


if __name__=="__main__":
    main()
