"""Counterfactual AC reactive-control study on the public ACTIVSg2000 case.

Run from gridwork-acpf with pyarrow, scipy and numpy installed.
"""
import argparse
from collections import Counter
from copy import deepcopy
import itertools
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/"arena"))
from identity import branch_ids, generator_ids
from replay import CASES, SITE, fetch_bundle, read_case
from solver import solve


CASE = "ACTIVSg2000"
ENGINES = ("matpower", "helmpy", "pandapower", "sienna", "surge")
TOL = 1e-4


def peak(x):
    return float(np.max(np.abs(x), initial=0.0))


class Network:
    def __init__(self, case):
        self.case = case
        self.b, self.g, self.l = (np.asarray(case[k], dtype=float) for k in ("bus","gen","branch"))
        self.base = float(case["baseMVA"])
        self.ids = self.b[:,0].astype(int)
        self.row = {n:i for i,n in enumerate(self.ids)}
        self.pv = self.b[:,1] == 2
        self.ref = self.b[:,1] == 3
        self.f, self.t = [np.array([self.row[int(n)] for n in self.l[:,k]]) for k in (0,1)]
        self.gen_bus = np.array([self.row[int(n)] for n in self.g[:,0]])
        self.online = self.g[:,7] > 0
        self.count = np.bincount(self.gen_bus[self.online], minlength=len(self.ids))
        self.lo = self.gen_sum(self.g[:,4])
        self.hi = self.gen_sum(self.g[:,3])
        self.target = np.array(self.b[:,7])
        self.target_spread = {}
        for i,g in enumerate(self.g):
            if self.online[i]:
                n = int(g[0])
                self.target[self.row[n]] = g[5]
                self.target_spread.setdefault(n, set()).add(float(g[5]))
        self.line_ids = branch_ids(CASE, case["branch"])
        self.gen_ids = generator_ids(case)

    def gen_sum(self, values):
        return np.bincount(self.gen_bus[self.online], weights=values[self.online], minlength=len(self.ids))

    def reconstruct(self, vm, va):
        v = vm*np.exp(1j*np.deg2rad(va))
        l = self.l
        tap = np.where(l[:,8] == 0, 1., l[:,8])*np.exp(1j*np.deg2rad(l[:,9]))
        series = l[:,10]/(l[:,2] + 1j*l[:,3])
        diag = series + 0.5j*l[:,4]*l[:,10]
        vf, vt = v[self.f], v[self.t]
        sf = self.base * vf * np.conj(diag*vf/np.abs(tap)**2 - series*vt/tap.conj())
        st = self.base * vt * np.conj(diag*vt - series*vf/tap)
        gen = (self.b[:,2]+1j*self.b[:,3]) + (self.b[:,4]-1j*self.b[:,5])*vm**2
        np.add.at(gen, self.f, sf)
        np.add.at(gen, self.t, st)
        return {"vm":vm, "va":va, "sf":sf, "st":st, "gen":gen}

    def read(self, engine, profile):
        run = f"{CASE}.{engine}.{profile}"
        url = f"{SITE}/files/{run}/"
        summary, tables, _, hashes = fetch_bundle(url, CASE, profile)
        if summary["run_id"] != run:
            raise ValueError("unexpected run identity")
        if set(tables["bus"]) != {str(i) for i in self.ids}:
            raise ValueError("source and voltage bus IDs differ")
        vm,va = [np.array([tables["bus"][str(i)][col] for i in self.ids]) for col in ("vm_pu","va_deg")]
        if not np.all(np.isfinite(vm)) or not np.all(np.isfinite(va)) or min(vm) <= 0:
            raise ValueError(f"invalid voltage state in {run}")
        st = self.reconstruct(vm,va)
        lines = self.l[:,10] > 0
        labels = [self.line_ids[i] for i in np.flatnonzero(lines)]
        if set(tables["branch"]) != set(labels):
            raise ValueError("published and source branch IDs differ")
        terminal = []
        for field, p, q in (("sf","p_from_mw","q_from_mvar"),("st","p_to_mw","q_to_mvar")):
            raw = np.array([tables["branch"][k][p]+1j*tables["branch"][k][q] for k in labels])
            delta = (st[field][lines] - raw) / self.base
            terminal.extend([peak(delta.real), peak(delta.imag)])
        gens = tables["gen"]
        expected_online = {self.gen_ids[i] for i in np.flatnonzero(self.online)}
        if not expected_online.issubset(gens) or not set(gens).issubset(set(self.gen_ids.values())):
            raise ValueError("published and source generator IDs differ")
        gp, gq = [np.array([gens.get(self.gen_ids[i],{}).get(col,0.) for i in range(len(self.g))])
                  for col in ("p_mw","q_mvar")]
        reported = self.gen_sum(gp) + 1j*self.gen_sum(gq)
        diff = (st["gen"] - reported) / self.base
        residuals = {"terminal_pq_pu":max(terminal), "reported_generation_pu":max(peak(diff.real),peak(diff.imag)),
                     "scheduled_p_nonref_pu":peak((st["gen"].real-self.gen_sum(self.g[:,1]))[~self.ref])/self.base,
                     "scheduled_q_pq_pu":peak((st["gen"].imag-self.gen_sum(self.g[:,2]))[self.b[:,1]==1])/self.base}
        return st, {"url":url, "file_sha256":hashes, "residuals":residuals,
                    "controls":self.controls(st), "published_summary":summary}

    def controls(self, st):
        q = st["gen"].imag
        dv = st["vm"] - self.target
        failures, states = [], {}
        for i in np.flatnonzero(self.pv):
            gap = self.base*TOL
            lo,hi = self.lo[i],self.hi[i]
            low,high = abs(q[i]-lo) <= gap, abs(q[i]-hi) <= gap
            reason = None
            if q[i] < lo-gap or q[i] > hi+gap:
                reason = "outside_Q_range"
            elif dv[i] > TOL and not low:
                reason = "above_voltage_target_without_Qmin"
            elif dv[i] < -TOL and not high:
                reason = "below_voltage_target_without_Qmax"
            state = "fixed" if low and high else ("Qmax" if high else "Qmin" if low else "interior")
            states[str(self.ids[i])] = state
            if reason:
                failures.append({"bus":int(self.ids[i]),"reason":reason,"vm_pu":float(st["vm"][i]),
                                "target_pu":float(self.target[i]),"q_mvar":float(q[i]),
                                "qmin_mvar":float(lo),"qmax_mvar":float(hi),"online_units":int(self.count[i])})
        slack = []
        for i in np.flatnonzero(self.ref):
            slack.append({"bus":int(self.ids[i]),"target_pu":float(self.target[i]),"vm_pu":float(st["vm"][i]),
                          "q_mvar":float(q[i]),"qmin_mvar":float(self.lo[i]),"qmax_mvar":float(self.hi[i])})
        return {"pv_state_counts":dict(Counter(states.values())), "pv_states":states,
                "pv_control_failures":failures,"slack":slack}


def compare(a, b, base):
    angle = np.abs(np.angle(np.exp(1j*np.deg2rad(a["va"]-b["va"]))))
    vm = np.abs(a["vm"]-b["vm"])
    terminal = [np.maximum(np.abs((a[k]-b[k]).real), np.abs((a[k]-b[k]).imag))/base for k in ("sf","st")]
    return {"buses_outside_tol":int(np.count_nonzero((vm>TOL)|(angle>TOL))),
            "terminals_outside_tol":sum(int(np.count_nonzero(t>TOL)) for t in terminal),
            "max_vm_pu":peak(vm),"max_angle_rad":peak(angle),"max_terminal_pq_pu":max(map(peak, terminal))}


def solved(network, result):
    if not result.get("converged"):
        raise RuntimeError(f"candidate failed: {result['status']}")
    return network.reconstruct(np.array(result["vm_pu"]),np.array(result["va_deg"]))


def irreversible(network):
    """Forward experiment: start from unconstrained AC; fix every violated PV once."""
    case = deepcopy(network.case)
    rounds = []
    for _ in range(len(case["bus"])):
        result = solve(case, enforce_q_limits=False,tolerance=1e-9,max_iterations=50)
        state = solved(network,result)
        q = state["gen"].imag
        changes = []
        for i, bus in enumerate(case["bus"]):
            bus[7], bus[8] = result["vm_pu"][i],result["va_deg"][i]
            if int(bus[1]) != 2:
                continue
            if not (q[i] < network.lo[i]-1e-7 or q[i] > network.hi[i]+1e-7):
                continue
            limit = network.lo[i] if q[i] < network.lo[i] else network.hi[i]
            units = np.flatnonzero((network.gen_bus == i) & network.online)
            # Only the net specified Q enters the now-PQ bus equation.
            for j in units:
                case["gen"][j][2] = 0.
            case["gen"][units[0]][2] = float(limit)
            bus[1] = 1
            changes.append(int(bus[0]))
        if not changes:
            return state,rounds
        rounds.append(changes)
    raise RuntimeError("irreversible clamp did not finish")


def warm_release(network, state):
    case = deepcopy(network.case)
    for i,b in enumerate(case["bus"]):
        b[7],b[8] = float(state["vm"][i]),float(state["va"][i])
    return solved(network, solve(case,enforce_q_limits=True,tolerance=1e-9,max_iterations=50))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=Path("texas-controls.json"))
    args = parser.parse_args()
    case,source = read_case(CASE)
    network = Network(case)
    observed, data = {}, {}
    for profile in ("pf-basic-v1","pf-qlim-v1"):
        for engine in ENGINES:
            key = engine+"."+profile
            st,data[key] = network.read(engine,profile)
            observed[key] = st
    qlimited = {k:observed[k+".pf-qlim-v1"] for k in ENGINES}
    diff = lambda first, second: compare(first,second,network.base)
    reversible = solved(network,solve(case,enforce_q_limits=True,tolerance=1e-9,max_iterations=50))
    frozen, rounds = irreversible(network)
    pairs = {a+" vs "+b: diff(qlimited[a],qlimited[b]) for a,b in itertools.combinations(ENGINES,2)}
    hypotheses = {}
    for name,state in qlimited.items():
        recovered = warm_release(network,state)
        basic = observed[name+".pf-basic-v1"]
        hypotheses[name] = {"basic_vs_matpower_basic":diff(basic,observed["matpower.pf-basic-v1"]),
                            "basic_vs_own_limited":diff(basic,state),
                            "published_vs_reversible":diff(state,reversible),
                            "published_vs_irreversible":diff(state,frozen),
                            "warm_start_reversible_vs_matpower":diff(recovered,qlimited["matpower"])}
    report = {"case":CASE,"base_mva":network.base,"source":source,
              "methodology":"https://powerarena.dev/methodology/","comparison_threshold":TOL,
              "mixed_vset_groups":{str(k):sorted(v) for k,v in network.target_spread.items() if len(v)>1},
              "datasets":data,"published_pairs":pairs,"clamp_rounds":rounds,
              "counterfactual_controls":{"reversible":network.controls(reversible),"irreversible":network.controls(frozen)},
              "hypotheses":hypotheses}
    args.out.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    for key,value in data.items():
        print("DATA",key,json.dumps({"residuals":value["residuals"],"counts":value["controls"]["pv_state_counts"],
              "failures":value["controls"]["pv_control_failures"],"slack":value["controls"]["slack"]}))
    print("CLAMP_ROUNDS",json.dumps(rounds))
    print("PAIRS",json.dumps(pairs))
    print("HYPOTHESES",json.dumps(hypotheses))
    print("MIXED_SETPOINTS",json.dumps(report["mixed_vset_groups"]))


if __name__ == "__main__":
    main()
