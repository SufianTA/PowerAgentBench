"""Run fixed original-source conversions and compare oriented results by source row."""
from importlib import metadata
import hashlib
import inspect
import json
import math
import os
from pathlib import Path
import sys
import warnings

import numpy as np
from scipy.io import loadmat


HERE = Path(__file__).resolve().parent
GRID = HERE.parents[2]
sys.path.insert(0, str(GRID / "research" / "adapter_revision_trial" / "upstream"))
from measure import from_ppc, pp, project
sys.path.insert(0, str(HERE.parent / "aggregate"))
from equivalent import prepare


COHORT = {"primary": ("case14", "case57", "case118"), "extension": ("case9", "case30", "case39")}
VARIANTS = ("original", "small_first", "large_first")
ENGINES = ("matpower", "direct", "equivalent")
COLUMNS = ("from_p_mw", "from_q_mvar", "to_p_mw", "to_q_mvar")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def canonical_case(mpc):
    case = {"version": "2", "baseMVA": float(mpc["baseMVA"])}
    for key in ("bus","gen","branch","gencost"):
        if key in mpc:
            case[key] = np.atleast_2d(mpc[key]).tolist()
    return case


def solve(case, selected_bus, enforce, use_equivalent):
    stage = "prepare"
    try:
        prepared = prepare(case) if use_equivalent else None
        effective = prepared.case if prepared else case
        raw = {k: np.array(v, dtype=float, copy=True) if k in ("bus","gen","branch","gencost") else v
               for k,v in effective.items()}
        stage = "convert"
        net = from_ppc(raw, f_hz=60, validate_conversion=False)
        stage = "solve"
        starts = {int(row[0]): row[7:9] for row in effective["bus"]}
        pp.runpp(net, algorithm="nr", calculate_voltage_angles=True, trafo_model="pi", numba=False,
                 lightsim2grid=False, enforce_q_lims=bool(enforce), init="auto",
                 init_vm_pu=np.array([starts[int(i)][0] for i in net.bus.index]),
                 init_va_degree=np.array([starts[int(i)][1] for i in net.bus.index]),
                 max_iteration=50, tolerance_mva=1e-9)
        if not net.converged:
            raise ValueError("Native solver returned unsuccessful")
        stage = "project"
        state, mapping = project(effective, net)
        q = state["generation_by_bus_mva"][state["bus_ids"].index(selected_bus)][1]
        if prepared:
            restored = prepared.source_results([tuple(row["mva"]) for row in mapping["gen"]])
            source_q = math.fsum(power[1] for power, row in zip(restored,case["gen"])
                                 if row[0] == selected_bus and row[7] > 0)
            if not math.isclose(q,source_q,abs_tol=1e-7,rel_tol=1e-12):
                raise ValueError("Restored unit Q does not sum to the native bus result")
        terminals = np.column_stack([state["branch_from_mva"],state["branch_to_mva"]]).tolist()
        result = {"status":"assessed","bus_ids":state["bus_ids"],"vm_pu":state["vm_pu"],
                  "q_mvar":q, "terminal_mw_mvar":terminals}
        encode(result)
        return result
    except Exception as error:
        return {"status":"unavailable","stage":stage,"reason":type(error).__name__+": "+str(error)}


def comparison(left, right, base, branches, selected_bus):
    if left["status"] != "assessed" or right["status"] != "assessed":
        return {"status":"unassessed"}
    assert left["bus_ids"]==right["bus_ids"]
    vm=np.abs(np.array(left["vm_pu"])-right["vm_pu"])
    terminals=np.abs(np.array(left["terminal_mw_mvar"])-right["terminal_mw_mvar"])/base
    assert terminals.shape==(len(branches),4)
    bus=int(vm.argmax())
    row,col=np.unravel_index(terminals.argmax(),terminals.shape)
    q=abs(left["q_mvar"]-right["q_mvar"])/base
    values=[float(vm.max()),float(terminals.max()),float(q)]
    assert all(math.isfinite(v) for v in values)
    outcomes=["within" if v<=1e-6 else "exceeds" for v in values]
    return {"status":"exceeds" if "exceeds" in outcomes else "within",
            "vm_pu":values[0],"vm_decision":outcomes[0],"source_bus":int(left["bus_ids"][bus]),
            "terminal_pu":values[1],"terminal_decision":outcomes[1],"source_branch_row":int(row)+1,
            "branch_ends":branches[row],"terminal_component":COLUMNS[col],"split_bus_q_pu":values[2],
            "split_bus_q_decision":outcomes[2],"split_bus":selected_bus}


def run(folder):
    outputs, raw = {}, {}
    for cohort,names in COHORT.items():
        for name in names:
            casefile = Path(os.environ["MATPOWER_DIR"])/"data"/(name+".m")
            panel={"cohort":cohort,"source_sha256":sha(casefile.read_bytes()),"variants":{},
                   "attempts":[],"pairs":[],"against_matpower":[]}
            outputs[name] = panel
            unavailable = folder/(name+"-ineligible.txt")
            if unavailable.exists():
                panel["selection_reason"] = unavailable.read_text()
                for variant in VARIANTS:
                    for profile in (0,1):
                        for engine in ENGINES:
                            panel["attempts"].append(dict(engine=engine,enforce=profile,variant=variant,
                                status="unavailable",stage="selection",reason=panel["selection_reason"]))
                continue
            for variant in VARIANTS:
                stem=name+"-"+variant
                data=loadmat(folder/(stem+".mat"),simplify_cells=True)
                case=canonical_case(data["mpc"])
                bid=int(data["bus_id"])
                pick=int(data["pick"])
                base=case["baseMVA"]
                branches=[[int(b[0]),int(b[1])] for b in case["branch"]]
                if variant=="original":
                    panel["selected_bus"]=bid
                    panel["source_gen_row_1based"]=pick
                    panel["base_mva"]=base
                    panel["bus_count"]=len(case["bus"])
                    panel["branch_count"]=len(branches)
                    panel["missing_base_kv_buses"]=sum(b[9]<=0 for b in case["bus"])
                assert panel["selected_bus"]==bid
                panel["variants"][variant]={"case_sha256":sha(encode(case)),"generators":len(case["gen"])}
                for enforce in (0,1):
                    for engine in ENGINES:
                        if engine=="matpower":
                            obj=json.loads((folder/(stem+f"-{enforce}-native.json")).read_bytes())
                            if obj["status"]!="assessed":
                                obj["stage"]="solve"
                        else:
                            with warnings.catch_warnings():
                                warnings.simplefilter("ignore",RuntimeWarning)
                                obj=solve(case,bid,enforce,engine=="equivalent")
                        stamp=sha(encode(obj))
                        raw[stamp]=obj
                        rec={"engine":engine,"enforce":enforce,"variant":variant,
                             "status":obj["status"],"state_sha256":stamp}
                        if obj["status"]!="assessed":
                            rec.update(reason=obj["reason"],stage=obj.get("stage","solve"))
                        panel["attempts"].append(rec)
            def get(engine,profile,variant):
                ids=[z["state_sha256"] for z in panel["attempts"]
                     if z["engine"]==engine and z["enforce"]==profile and z["variant"]==variant]
                assert len(ids)==1
                return raw[ids[0]]
            for profile in (0,1):
                for engine in ENGINES:
                    for a,b in (("original","small_first"),("original","large_first"),("small_first","large_first")):
                        obs=comparison(get(engine,profile,a),get(engine,profile,b),base,branches,bid)
                        panel["pairs"].append({"engine":engine,"enforce":profile,"left":a,"right":b,**obs})
                for engine in ENGINES[1:]:
                    for v in VARIANTS:
                        obs=comparison(get("matpower",profile,v),get(engine,profile,v),base,branches,bid)
                        panel["against_matpower"].append({"engine":engine,"enforce":profile,"variant":v,**obs})
            print(name, sum(r["status"]=="assessed" for r in panel["attempts"]),"/18",flush=True)
    return ({"schema":1,"runner":os.environ["GITHUB_SHA"],"run":os.environ["GITHUB_RUN_ID"],
             "pandapower":os.environ["PANDA_REV"],"matpower":os.environ["MATPOWER_REV"],
             "equivalent_source":os.environ["EQUIV_REV"],
             "equivalent_sha256":sha(Path(inspect.getfile(prepare)).read_bytes()),
             "converter_sha256":sha(Path(inspect.getfile(from_ppc)).read_bytes()),
             "versions":{k:metadata.version(k) for k in ("pandapower","PYPOWER","numpy","scipy","pandas")},
             "cases":outputs}, raw)


if __name__=="__main__":
    ledger,raw=run(Path(sys.argv[1]))
    out=Path(sys.argv[2])
    out.mkdir(exist_ok=True)
    (out/"transfer.json").write_bytes(encode(ledger)+b"\n")
    (out/"states.json").write_bytes(encode(raw)+b"\n")
