"""Compare two representations by original bus, branch and generator row."""
import hashlib
import inspect
import json
import os
from pathlib import Path
import sys

import numpy as np
from scipy.io import loadmat

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "transfer"))
from transfer import canonical_case, comparison, encode, from_ppc, pp, prepare, project, sha


def solve(case, source_rows, profile, equivalent):
    stage = "prepare"
    units = []
    try:
        transformed = prepare(case) if equivalent else None
        source = transformed.case if transformed else case
        raw = {k:np.array(v,dtype=float,copy=True) if k in ("bus","gen","branch","gencost") else v
               for k,v in source.items()}
        stage = "convert"
        net = from_ppc(raw,f_hz=60,validate_conversion=False)
        if not transformed:
            for i,g in enumerate(case["gen"]):
                if g[0]!=101:
                    continue
                lookup=net._from_ppc_lookups["gen"].loc[i]
                element=net[str(lookup.element_type)].loc[int(lookup.element)]
                assert int(element.bus)==101 and bool(element.in_service)==bool(g[7])
                units.append(dict(source_row=source_rows[i],representation_row=i+1,
                                  kind=str(lookup.element_type),active=bool(g[7]),
                                  qmin_mvar=g[4],qmax_mvar=g[3]))
        starts={int(row[0]):row[7:9] for row in source["bus"]}
        stage="solve"
        pp.runpp(net,algorithm="nr",calculate_voltage_angles=True,trafo_model="pi",numba=False,
                 lightsim2grid=False,enforce_q_lims=bool(profile),init="auto",
                 init_vm_pu=np.array([starts[int(i)][0] for i in net.bus.index]),
                 init_va_degree=np.array([starts[int(i)][1] for i in net.bus.index]),
                 tolerance_mva=1e-9,max_iteration=50)
        if not net.converged:
            raise ValueError("Native solver returned unsuccessful")
        stage="project"
        state,mapping=project(source,net)
        powers=[r["mva"] for r in mapping["gen"]]
        if transformed:
            powers=transformed.source_results(powers)
            units=[dict(source_row=source_rows[i],representation_row=i+1,kind="equivalent_reconstruction",
                        active=bool(g[7]),qmin_mvar=g[4],qmax_mvar=g[3])
                   for i,g in enumerate(case["gen"]) if g[0]==101]
        for u in units:
            u["p_mw"],u["q_mvar"]=powers[u["representation_row"]-1]
        result=dict(status="assessed",bus_ids=state["bus_ids"],vm_pu=state["vm_pu"],
                    terminal_mw_mvar=np.column_stack([state["branch_from_mva"],state["branch_to_mva"]]).tolist(),
                    q_mvar=state["generation_by_bus_mva"][state["bus_ids"].index(101)][1],units=units)
        assert abs(sum(u["q_mvar"] for u in units)-result["q_mvar"])<1e-7
        encode(result)
        return result
    except Exception as error:
        return dict(status="unavailable",stage=stage,reason=type(error).__name__+": "+str(error),units=units)


def run(folder):
    parent=Path(os.environ["PGLIB_DIR"])/"pglib_opf_case73_ieee_rts.m"
    ledger=dict(schema=1,runner=os.environ["GITHUB_SHA"],run=os.environ["GITHUB_RUN_ID"],
                pglib=os.environ["PGLIB_REV"],matpower=os.environ["MATPOWER_REV"],
                pandapower=os.environ["PANDA_REV"],equivalent_source=os.environ["EQUIV_REV"],
                equivalent_sha256=sha(Path(inspect.getfile(prepare)).read_bytes()),
                converter_sha256=sha(Path(inspect.getfile(from_ppc)).read_bytes()),
                source_sha256=sha(parent.read_bytes()),source_bytes=parent.stat().st_size,
                attempts=[],comparisons=[])
    raw={}
    names=("matpower","direct","equivalent")
    eligible=not (folder/"ineligible.txt").exists()
    for reverse in (0,1):
        if eligible:
            data=loadmat(folder/f"input-{reverse}.mat",simplify_cells=True)
            case=canonical_case(data["mpc"])
            source_rows=[int(i) for i in np.atleast_1d(data["source_rows"])]
            base=case["baseMVA"]
            branches=[[int(b[0]),int(b[1])] for b in case["branch"]]
            if not reverse:
                ledger.update(base_mva=base,buses=len(case["bus"]),branches=len(branches),
                              source_bus101_units=[dict(source_row=i+1,pg_mw=g[1],qg_mvar=g[2],qmin_mvar=g[4],
                                                       qmax_mvar=g[3],vg=g[5],active=g[7]>0)
                                                   for i,g in enumerate(case["gen"]) if g[0]==101],
                              reference_groups=[dict(bus=int(b[0]),online_source_rows=[i+1 for i,g in enumerate(case["gen"])
                                                if g[0]==b[0] and g[7]>0]) for b in case["bus"] if b[1]==3])
        for profile in (0,1):
            for engine in names:
                if not eligible:
                    state=dict(status="unavailable",stage="selection",reason=(folder/"ineligible.txt").read_text())
                elif engine=="matpower":
                    state=json.loads((folder/f"{reverse}-{profile}-native.json").read_bytes())
                else:
                    state=solve(case,source_rows,profile,engine=="equivalent")
                stamp=sha(encode(state))
                raw[stamp]=state
                record=dict(engine=engine,reverse=reverse,enforce=profile,
                            status=state["status"],state_sha256=stamp)
                if eligible:
                    record["case_sha256"]=sha(encode(case))
                if state["status"]!="assessed":
                    record.update(stage=state["stage"],reason=state["reason"])
                ledger["attempts"].append(record)
    def get(e,p,v):
        chunk=[r for r in ledger["attempts"] if r["engine"]==e and r["enforce"]==p and r["reverse"]==v]
        assert len(chunk)==1
        return raw[chunk[0]["state_sha256"]]
    for p in (0,1):
        for e in names:
            obs=comparison(get(e,p,0),get(e,p,1),ledger.get("base_mva"),branches if eligible else [],101)
            ledger["comparisons"].append(dict(test="order",engine=e,enforce=p,**obs))
        for e in names[1:]:
            for v in (0,1):
                obs=comparison(get("matpower",p,v),get(e,p,v),ledger.get("base_mva"),branches if eligible else [],101)
                ledger["comparisons"].append(dict(test="against_matpower",engine=e,enforce=p,reverse=v,**obs))
    return ledger,raw


if __name__=="__main__":
    out=Path(sys.argv[2]); out.mkdir(exist_ok=True)
    measured,states=run(Path(sys.argv[1]))
    (out/"natural.json").write_bytes(encode(measured)+b"\n")
    (out/"states.json").write_bytes(encode(states)+b"\n")
