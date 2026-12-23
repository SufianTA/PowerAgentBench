"""Solver-neutral metamorphic tests for balanced, fixed-control AC power flow.

Run from gridwork-acpf: python conformance/suite.py --out conformance_results.json
The metamorphic grader does not use a solver result from a different engine as
ground truth. Each engine must independently preserve the same physical solution.
"""
import argparse
from copy import deepcopy
import hashlib
import importlib.metadata
import inspect
import json
from pathlib import Path
import sys
import numpy as np
from pypower.api import case9, case14, case118, ppoption, runpf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from solver import solve


from grade import LIMITS, compare
TRANSFORMS = ("bus_identity", "branch_order", "angle_reference", "parallel_split")


def pairs(values):
    return np.column_stack([values.real, values.imag]).tolist()


def run_engine(name, case):
    if name == "gridwork":
        return solve(case, tolerance=1e-9, max_iterations=50)
    solved, success = runpf(deepcopy(case), ppoption(VERBOSE=0, OUT_ALL=0, PF_TOL=1e-9, PF_MAX_IT=50))
    if not success:
        return {"converged":False, "status":"unconverged"}
    bus, line, gen = (solved[k] for k in ("bus","branch","gen"))
    idx = {int(b[0]): i for i,b in enumerate(bus)}
    generation = np.zeros(len(bus),dtype=complex)
    for g in gen[gen[:,7] > 0]:
        generation[idx[int(g[0])]] += complex(g[1],g[2])
    return {"converged":True, "bus_ids":bus[:,0].astype(int).tolist(), "vm_pu":bus[:,7].tolist(),
            "va_deg":bus[:,8].tolist(), "branch_from_mva":line[:,13:15].tolist(),
            "branch_to_mva":line[:,15:17].tolist(), "generation_by_bus_mva":pairs(generation)}


def variant(source, mode):
    """Return equivalent physical case and its explicit original-to-transformed row correspondence."""
    case = deepcopy(source)
    bus, line, gen = case["bus"],case["branch"],case["gen"]
    labels = [int(v) for v in bus[:,0]]
    links = [[i] for i in range(len(line))]
    remap = {i:i for i in labels}
    shift = 0.0
    if mode == "bus_identity":
        remap = {k: 501+7*i for i,k in enumerate(reversed(labels))}
        for array, cols in ((bus,[0]),(line,[0,1]),(gen,[0])):
            for col in cols:
                array[:,col] = [remap[int(v)] for v in array[:,col]]
        case["bus"] = bus[::-1].copy()
    elif mode == "branch_order":
        order = np.random.default_rng(143).permutation(len(line))
        inverse = np.argsort(order)
        case["branch"] = line[order].copy()
        links = [[int(inverse[i])] for i in range(len(line))]
    elif mode == "angle_reference":
        shift = 31.75
        bus[:,8] += shift
    elif mode == "parallel_split":
        # Preserve both terms of the pi model at each terminal, including its
        # off-nominal tap/phase. The two new circuit rows have disjoint IDs.
        candidates = np.flatnonzero((line[:,10]>0) & (np.hypot(line[:,2],line[:,3])>0))
        transformers = [int(i) for i in candidates if line[i,8] not in (0,1) or line[i,9] != 0]
        i = transformers[0] if transformers else int(candidates[0])
        line[i,2:4] *= 2
        line[i,4:8] *= .5  # charging B and three MVA ratings
        case["branch"] = np.vstack([line,line[i].copy()])
        links[i].append(len(line))
    else:
        raise ValueError(f"Unrecognized transform {mode}")
    return case, {"bus_map":remap, "branch_targets":links, "angle_shift_deg":shift}


def fault_controls(baseline, case):
    _, identity = variant(case,"angle_reference")
    identity["angle_shift_deg"] = 0
    out = []
    for name, metric in (("branch_receiving_q","branch_terminal_pu"),
                         ("bus_generation_p","generation_pu"),("bus_angle","angle_deg"),
                         ("voltage_magnitude","vm_pu"),("duplicate_branch_row","invalid_evidence")):
        trial, mapping = deepcopy(baseline), deepcopy(identity)
        if name == "branch_receiving_q":
            trial["branch_to_mva"][0][1] += 0.1
        elif name == "bus_generation_p":
            trial["generation_by_bus_mva"][0][0] += 0.1
        elif name == "bus_angle":
            trial["va_deg"][0] += .02
        elif name == "voltage_magnitude":
            trial["vm_pu"][0] += .001
        else:
            mapping["branch_targets"][1] = mapping["branch_targets"][0]
        grade = compare(baseline,trial,mapping,case["baseMVA"])
        caught = not grade["passed"] and (metric in grade.get("failed_metrics",[]) or metric == grade.get("reason"))
        out.append({"fault":name,"expected":metric,"detected":caught,"grade":grade})
    return out


def fixture_case(case):
    return {k:np.asarray(case[k]).tolist() for k in ("baseMVA","bus","gen","branch")}


def emit(path, payload):
    path.write_text(json.dumps(payload,separators=(",",":"),allow_nan=False)+"\n")


def run_suite(fixtures=None):
    outcomes, negatives, sources = [], [], {}
    for fn in (case9,case14,case118):
        name = fn.__name__
        case = fn()
        payload = fixture_case(case)
        if fixtures is not None:
            folder = fixtures/name
            folder.mkdir(parents=True, exist_ok=True)
            emit(folder/"base.json",payload)
            # Keep each original public test file, including its provenance and notices.
            (folder/"source.py").write_bytes(Path(inspect.getfile(fn)).read_bytes())
            distribution = importlib.metadata.distribution("PYPOWER")
            for item in distribution.files or []:
                if item.name.lower().startswith(("license", "copying", "notice")):
                    (fixtures/f"PYPOWER-{item.name}").write_bytes(distribution.locate_file(item).read_bytes())
        sources[name] = hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        for engine in ("gridwork","pypower"):
            reference = run_engine(engine,case)
            for mode in TRANSFORMS:
                changed, mapping = variant(case,mode)
                if fixtures is not None and engine == 'gridwork':
                    emit(folder/f'{mode}.json', fixture_case(changed))
                    emit(folder/f'{mode}.map.json',mapping)
                result = compare(reference,run_engine(engine,changed),mapping,case["baseMVA"])
                outcomes.append({"case":name,"engine":engine,"transform":mode,**result})
            if name == "case9":
                negatives.extend({"engine":engine,**v} for v in fault_controls(reference,case))
    return {"schema":"gridwork-ac-conformance-v1", "profile":"fixed_controls_Q_unconstrained",
            "source_sha256":sources,"versions":{k:importlib.metadata.version(k) for k in ("numpy","scipy","PYPOWER")},
            "absolute_tolerances":LIMITS,"outcomes":outcomes,"negative_controls":negatives}


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--out",type=Path,default=Path("conformance_results.json"))
    args.add_argument('--fixtures',type=Path,help='Export equivalent input cases and identity maps')
    parsed = args.parse_args()
    result = run_suite(parsed.fixtures)
    parsed.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    good = sum(row["passed"] for row in result["outcomes"])
    caught = sum(row["detected"] for row in result["negative_controls"])
    print(f"{good}/{len(result['outcomes'])} equivalent-case checks passed; "
          f"{caught}/{len(result['negative_controls'])} intentional faults detected")
    for row in result["outcomes"]:
        print(row["engine"],row["case"],row["transform"],"PASS" if row["passed"] else row)
    return 0 if good == len(result["outcomes"]) and caught == len(result["negative_controls"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
