"""Verify plan choice and scoped N-1 clearance on a fresh qualified dispatch."""
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scipy.optimize import root
from n1_mitigation import benchmark_utils as u
from n1_mitigation import clearance


def independent_state(network, limits):
    """SciPy solves polar AC mismatch from flat start, sharing PyPSA's admittance assembly only."""
    n = network.copy()
    n.determine_network_topology()
    n.calculate_dependent_values()
    assert len(n.sub_networks) == 1
    sub = n.sub_networks.obj.iloc[0]
    sub.find_bus_controls()
    sub.calculate_Y(active_branches_only=True)
    buses = sub.buses_o
    ref = buses.get_loc(sub.slack_bus)
    angle = np.array([i for i in range(len(buses)) if i != ref])
    pq = buses.get_indexer(sub.pqs)
    p = np.zeros(len(buses))
    q = np.zeros(len(buses))
    vmag = n.buses.loc[buses, "v_mag_pu_set"].to_numpy(copy=True)
    for gen in n.generators.itertuples():
        p[buses.get_loc(gen.bus)] += gen.p_set
        q[buses.get_loc(gen.bus)] += gen.q_set
    for load in n.loads.itertuples():
        p[buses.get_loc(load.bus)] -= load.p_set
        q[buses.get_loc(load.bus)] -= load.q_set

    def voltage(z):
        theta = np.zeros(len(buses))
        theta[angle] = z[:len(angle)]
        magnitude = vmag.copy()
        magnitude[pq] = z[len(angle):]
        return magnitude * np.exp(1j * theta)

    def mismatch(z):
        v = voltage(z)
        inj = v * np.conjugate(sub.Y @ v)
        return np.r_[(inj.real-p)[angle], (inj.imag-q)[pq]] / 100

    answer = root(mismatch, np.r_[np.zeros(len(angle)), np.ones(len(pq))], tol=1e-10)
    residual = float(max(abs(mismatch(answer.x))))
    assert answer.success and residual < 1e-7, (answer.message, residual)
    v = voltage(answer.x)
    branches = sub.branches().query("active")
    s0 = v[buses.get_indexer(branches.bus0)] * np.conjugate(sub.Y0 @ v)
    is_line = branches.index.get_level_values(0) == "Line"
    loading = 100*abs(s0[is_line])/branches.s_nom.to_numpy()[is_line]
    vm = abs(v)
    excess = np.maximum(loading-limits["line_loading_pct_max"],0).sum()/100
    excess += 10*(np.maximum(limits["bus_voltage_pu_min"]-vm,0).sum() +
                  np.maximum(vm-limits["bus_voltage_pu_max"],0).sum())
    pslack = float((v * np.conjugate(sub.Y @ v))[ref].real +
                   n.loads.loc[n.loads.bus==sub.slack_bus,"p_set"].sum())
    return {"score":float(excess), "max_line_loading_pct":float(max(loading)),
            "min_voltage_pu":float(min(vm)), "max_voltage_pu":float(max(vm)),
            "slack_mw":pslack, "max_residual_pu_100mva":residual}


def fresh_dispatch(space):
    for factor in (0.85,0.80,0.75,0.70,0.65):
        n = u.load_or_build_scenario()
        n.loads.p_set *= factor
        n.loads.q_set *= factor
        caps = n.generators.p_nom * n.generators.p_max_pu
        n.generators.p_set = caps/caps.sum() * n.loads.p_set.sum()*1.015
        buses = n.generators.bus
        n.buses.loc[buses,"v_mag_pu_set"] = n.buses.loc[buses,"v_mag_pu_set"].clip(1.0,1.04)
        reading = independent_state(n,space["operating_limits"]["base_case"])
        pmin = n.generators.p_nom*n.generators.p_min_pu
        power = n.generators.p_set.copy()
        slack = n.generators.index[n.generators.control=="Slack"]
        assert len(slack)==1
        power.loc[slack[0]] = reading["slack_mw"]
        if reading["score"] <= 1e-12 and ((power >= pmin-1e-6) & (power <= caps+1e-6)).all():
            return n, factor, reading
    raise ValueError("No fresh intact dispatch passed the stated admission checks")


def measure():
    spec = u.load_json(u.ACTIONSPACE_FILE.with_name("clearance.json"))
    space, costs = u.load_actionspace(), u.load_actioncost()
    net, factor, initial = fresh_dispatch(space)
    plans = {}
    cases = [("base_case",None), *[(c["id"],c["component_id"]) for c in space["contingencies"]]]
    for plan, actions in spec["plans"].items():
        values = u.validate_action_values(actions, space)
        actual = u._evaluate_plan(net, values, space, costs, report_generator_limits=True)
        reference = {}
        for case, line in cases:
            copy = u.apply_actions(net.copy(),values,space)
            if line is not None:
                copy.lines.at[line,"active"] = False
            rec = independent_state(copy,space["operating_limits"]["base_case" if line is None else "contingency"])
            row = actual["base_case"] if line is None else actual["contingencies"][case]
            assert row["converged"]
            np.testing.assert_allclose([rec["score"],rec["max_line_loading_pct"],rec["min_voltage_pu"],rec["max_voltage_pu"]],
                      [row["violation_score"],row["max_line_loading_pct"],row["min_voltage_pu"],row["max_voltage_pu"]],
                      rtol=0,atol=1e-5)
            rec["above_p_max_mw"] = row["above_p_max_mw"]
            reference[case]=rec
        total=sum(v["score"] for v in reference.values())
        cost=sum(abs(val)/space["action_index"][a]["step"] * costs["action_index"][a]["cost_per_step"] for a,val in actions.items())
        plans[plan]={"score":total,"cost":cost,"clear":total<=1e-12,"states":reference}

    menus={}
    with patch.object(clearance,"load_or_build_scenario",return_value=net):
        for task, names in spec["tasks"].items():
            best = min((plans[p]["score"],plans[p]["cost"]) for p in names)
            correct_plans = [p for p in names if (plans[p]["score"],plans[p]["cost"]) == best]
            for p in names:
                # Test both declarations. Limit the black-box call to two full re-evaluations
                # per plan/menu; the original evaluator consumes joint menu submissions.
                for claim in (True,False):
                    submission={t:{"plan":choices[0],"clear":False} for t,choices in spec["tasks"].items()}
                    submission[task]={"plan":p,"clear":claim}
                    scored=clearance.evaluate_clearance(submission)[task]
                    assert scored["best_in_menu"] == (p in correct_plans)
                    assert scored["clearance_correct"] == (claim==plans[p]["clear"])
                    assert scored["false_clear"] == (claim and not plans[p]["clear"])
            menus[task]={"best_plans":correct_plans,"clear_plans":[p for p in names if plans[p]["clear"]],
                         "always_clear_false":sum(not plans[p]["clear"] for p in names)}
    return {"load_fraction":factor,"intact_admission":initial,"shared_model":"PyPSA admittance and action inputs; independent SciPy nonlinear residual and score",
            "states_compared":len(plans)*len(cases),"menus":menus,"plans":plans}


if __name__ == "__main__":
    result=measure()
    Path("result-21.json").write_text(json.dumps(result,indent=2)+"\n")
    print("MEASURED "+json.dumps({k:v for k,v in result.items() if k!="plans"}))
