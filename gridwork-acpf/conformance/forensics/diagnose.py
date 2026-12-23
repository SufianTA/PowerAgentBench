"""Test two specific hypotheses in six unchanged PowerArena v1 result bundles."""
import argparse
import cmath
import json
import math
from pathlib import Path
import sys

ARENA = Path(__file__).resolve().parents[2]/"arena"
sys.path.insert(0,str(ARENA))
from replay import read_case, fetch_bundle, COLUMNS
from identity import branch_ids, generator_ids
sys.path.insert(0,str(ARENA/"diagnostics"))
from diagnostics.diagnose import align, compare_fields

TOL = 1e-4
CASES = {"case118": [("pypsa","pf-basic-v1"), ("lightsim2grid","pf-basic-v1"),
                     ("pandapower","pf-basic-v1"), ("pandapower","pf-qlim-v1")],
         "ACTIVSg2000":[("lightsim2grid","pf-basic-v1"),("pandapower","pf-basic-v1")]}

# Fractions of total B assigned to the from and to terminal respectively.
MODELS = {"full_pi":(.5,.5), "omit_both":(0,0), "omit_from":(0,.5), "omit_to":(.5,0),
          "all_at_from":(1,0), "all_at_to":(0,1), "double_both":(1,1)}


def wrap(rad):
    return math.remainder(rad,2*math.pi)


def voltage(rows,bus):
    v = rows["bus"][str(bus)]
    return cmath.rect(v["vm_pu"],math.radians(v["va_deg"]))


def gauge(case, ref, trial):
    slack, = [b for b in case["bus"] if int(b[1]) == 3]
    s = str(int(slack[0]))
    if ref["bus"].keys() != trial["bus"].keys():
        raise ValueError("Gauge diagnostic requires a complete bus join")
    diff = {i:wrap(math.radians(b["va_deg"]-ref["bus"][i]["va_deg"])) for i,b in trial["bus"].items()}
    offset = diff[s]
    aligned = {i:wrap(d-offset) for i,d in diff.items()}
    relative = []
    for line in case["branch"]:
        if line[10]>0:
            f,t = str(int(line[0])),str(int(line[1]))
            relative.append(abs(wrap(diff[f]-diff[t])))
    # Deliberately damage a single non-slack angle: real spatial errors must survive alignment.
    other = next(i for i in diff if i != s)
    negative = abs(wrap(diff[other]+.002-offset))
    return {"slack_bus":int(s), "source_slack_va_deg":slack[8],
            "reference_slack_va_deg":ref["bus"][s]["va_deg"], "trial_slack_va_deg":trial["bus"][s]["va_deg"],
            "signed_trial_minus_reference_slack_rad":offset, "bus_count":len(diff),
            "raw_angle_max_rad":max(map(abs,diff.values())), "raw_angle_failures":sum(abs(d)>TOL for d in diff.values()),
            "anchored_max_rad":max(map(abs,aligned.values())), "anchored_failures":sum(abs(d)>TOL for d in aligned.values()),
            "max_branch_angle_drop_difference_rad":max(relative), "evaluated_branches":len(relative),
            "negative_control":{"bus":other,"injected_rad":.002,"corrected_error_rad":negative,"detected":negative>TOL}}


def branch_receipt(row, uid, output, base):
    f,t = int(row[0]),int(row[1])
    vf,vt = voltage(output,f),voltage(output,t)
    tap = ((row[8] or 1)*cmath.exp(1j*math.radians(row[9])))
    u = vf/tap
    current = (u-vt)/complex(row[2],row[3])
    # End powers in per unit entering the series element. A positive shunt
    # susceptance at a terminal contributes negative reactive flow into it.
    sf,st = u*current.conjugate(),-vt*current.conjugate()
    b = row[4]
    data = output["branch"][uid]
    observed = [data["q_from_mvar"]/base,data["q_to_mvar"]/base]
    squared = [abs(u)**2,abs(vt)**2]
    series_q = [sf.imag,st.imag]
    predictions = {key:[series_q[i]-b*fractions[i]*squared[i] for i in (0,1)]
                   for key,fractions in MODELS.items()}
    errors = {key:max(abs(v-o) for v,o in zip(q,observed)) for key,q in predictions.items()}
    return {"branch":uid,"from_bus":f,"to_bus":t,"raw_matpower_tap":row[8],"shift_deg":row[9],
            "br_b_pu":b,"r_pu":row[2],"x_pu":row[3],"vm_from_pu":abs(vf),"vm_to_pu":abs(vt),
            "observed_terminal_q_pu":observed,"full_pi_q_pu":predictions["full_pi"],"series_only_q_pu":series_q,
            "observed_minus_full_q_pu":[o-v for o,v in zip(observed,predictions["full_pi"])],
            "predicted_omission_difference_pu":[b*v*.5 for v in squared],
            "p_from_to_max_residual_pu":max(abs(sf.real-data["p_from_mw"]/base),abs(st.real-data["p_to_mw"]/base)),
            "model_max_abs_q_residual_pu":errors,"models_within_tolerance":[k for k,e in errors.items() if e<=TOL]}


def q_balance(case, rows, all_rows, predicted):
    """Nodal Q residual using reported generation and both published branch terminals."""
    base = case["baseMVA"]
    gap = {int(b[0]): (b[3] - b[5]*abs(voltage(rows,int(b[0])))**2)/base
           for b in case["bus"] if int(b[1]) != 4}
    gen_map = generator_ids(case)
    for i, g in enumerate(case["gen"]):
        if g[7] > 0:
            gap[int(g[0])] -= rows["gen"][gen_map[i]]["q_mvar"]/base
    corrected_delta = {n:0. for n in gap}
    for uid,line in all_rows.items():
        f,t = int(line[0]),int(line[1])
        branch = rows["branch"][uid]
        gap[f] += branch["q_from_mvar"]/base
        gap[t] += branch["q_to_mvar"]/base
        if uid in predicted:
            tap = line[8] or 1
            corrected_delta[f] -= .5*line[4]*abs(voltage(rows,f)/tap)**2
            corrected_delta[t] -= .5*line[4]*abs(voltage(rows,t))**2
    fixed = {n:v + corrected_delta[n] for n,v in gap.items()}
    def summarize(values):
        bus = max(values,key=lambda n:abs(values[n]))
        return {"max_abs_pu":abs(values[bus]),"bus":bus,"signed_pu":values[bus],
                "buses_over_arena_threshold":sum(abs(x)>TOL for x in values.values())}
    return {"as_published":summarize(gap),"after_adding_predicted_missing_terminal_charging":summarize(fixed)}


def charging(name,case,ref,trial):
    base = case["baseMVA"]
    labels = branch_ids(name,case["branch"])
    all_rows = {labels[i]:row for i,row in enumerate(case["branch"]) if row[10]>0}
    if set(all_rows) != set(trial["branch"]) or set(all_rows) != set(ref["branch"]):
        raise ValueError("Branch identity mismatch")
    expected = sorted(uid for uid,row in all_rows.items() if row[8] == 1 and row[4] != 0)
    raw = sorted(uid for uid in all_rows if any(abs(trial["branch"][uid][c]-ref["branch"][uid][c])/base>TOL
                                              for c in ("q_from_mvar","q_to_mvar")))
    evidence = {uid:branch_receipt(row,uid,trial,base) for uid,row in all_rows.items()}
    failed_pi = sorted(uid for uid,rec in evidence.items() if rec["model_max_abs_q_residual_pu"]["full_pi"]>TOL)
    retained = [uid for uid in all_rows if uid not in expected]
    details = set(raw)|set(expected)|set(failed_pi)
    # Triplicate input-matched controls on the synthetic grid use MATPOWER's
    # zero tap sentinel, which is electrically identical to explicit unity.
    # IEEE 118 has no such parallel twins; use ordinary charged lines there.
    if name=="ACTIVSg2000":
        controls = [uid for uid,row in all_rows.items() if int(row[0])==7161 and int(row[1])==7292 and row[8]==0]
    else:
        controls = [uid for uid,row in all_rows.items() if row[8]==0 and abs(row[4])>.02][:3]
    pi_control = [branch_receipt(all_rows[uid],uid,ref,base) for uid in sorted(details)]
    max_error = lambda receipts, model:max((r["model_max_abs_q_residual_pu"][model] for r in receipts),default=0.)
    held = [evidence[u] for u in retained]
    test = [evidence[u] for u in expected]
    return {"trial_bus_q_balance":q_balance(case,trial,all_rows,set(expected)),
            "matpower_bus_q_balance":q_balance(case,ref,all_rows,set(expected)),
            "branch_count":len(all_rows),"raw_failing_branch_uids":raw,"full_pi_failing_branch_uids":failed_pi,
            "predicted_explicit_unity_charged_branch_uids":expected,
            "sets_identical":bool(expected) and set(raw)==set(expected)==set(failed_pi),
            "affected_terminals":[evidence[u] for u in sorted(details)],
            "matpower_positive_controls":pi_control,
            "other_charged_circuit_controls":[evidence[u] for u in controls],
            "max_full_pi_q_residual_other_branches_pu":max_error(held,"full_pi"),
            "max_series_only_q_residual_predicted_subset_pu":max_error(test,"omit_both"),
            "max_affected_matpower_full_pi_residual_pu":max_error(pi_control,"full_pi"),
            "max_active_flow_residual_all_branches_pu":max(r["p_from_to_max_residual_pu"] for r in evidence.values())}


def diagnose(pins):
    results = []
    for name, targets in CASES.items():
        case, provenance = read_case(name)
        gen_map = {uid:{'bus':int(case['gen'][i][0]),'online':case['gen'][i][7]>0}
                   for i,uid in generator_ids(case).items()}
        snapshots = {}
        for solver, profile in targets:
            for eid in ("matpower",solver):
                key = (eid,profile)
                if key not in snapshots:
                    run = f"{name}.{eid}.{profile}"
                    url = f"https://powerarena.dev/files/{run}/"
                    _,tables,_,hashes = fetch_bundle(url,name,profile)
                    if pins[run] != hashes:
                        raise ValueError(f"Published bytes differ from pinned release for {run}")
                    snapshots[key] = (tables, hashes)
            ref,ref_hashes = snapshots["matpower",profile]
            trial,hashes = snapshots[solver,profile]
            rec = {"case":name,"solver":solver,"profile":profile,"source_sha256":provenance["sha256"],
                   "candidate_hashes":hashes,"reference_hashes":ref_hashes}
            ref_bybus = align(ref,gen_map)[0]
            candidate_bybus = align(trial,gen_map)[0]
            raw = compare_fields(ref_bybus,candidate_bybus,case["baseMVA"])
            rec["raw_same_profile_comparison"] = {"match":raw["match"],"complete":raw["complete"],
                                                 "full_fields":{k:{"count":v["count"],"max":v["max"]}
                                                                for k,v in raw["fields"].items()}}
            if solver == "pypsa":
                rec["gauge"] = gauge(case,ref,trial)
                g = rec["gauge"]
                rec["angle_offset_hypothesis_supported"] = (g["raw_angle_failures"]==g["bus_count"] and
                    g["anchored_failures"]==0 and g["max_branch_angle_drop_difference_rad"]<=TOL and
                    g["negative_control"]["detected"])
            else:
                rec["charging"] = charging(name,case,ref,trial)
                c = rec["charging"]
                rec["terminal_charging_hypothesis_supported"] = (c["sets_identical"] and
                    all(x["models_within_tolerance"] == ["omit_both"] for x in c["affected_terminals"]) and
                    all(x["models_within_tolerance"] == ["full_pi"] for x in c["other_charged_circuit_controls"]) and
                    c["max_affected_matpower_full_pi_residual_pu"]<=TOL and
                    c["trial_bus_q_balance"]["after_adding_predicted_missing_terminal_charging"]["max_abs_pu"]<=TOL and
                    c["matpower_bus_q_balance"]["after_adding_predicted_missing_terminal_charging"]["max_abs_pu"]>TOL)
            results.append(rec)
    return {"schema":"gridwork-release-forensics-v1","publisher_harness":"745ce61","input":"MATPOWER 8.0",
            "powerio":"0.12.5","threshold_pu_or_angle_rad":TOL,"records":results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pins",type=Path,required=True)
    parser.add_argument("--output",type=Path,default=Path("forensics-results.json"))
    args = parser.parse_args()
    pins = json.loads(args.pins.read_text())
    if "cases" in pins:
        pins = {f"{r['case']}.{r['solver']}.{r['profile']}":r["file_hashes"]
                for c in pins["cases"].values() for r in c["runs"] if "file_hashes" in r}
    payload = diagnose(pins)
    args.output.write_text(json.dumps(payload,indent=2,allow_nan=False)+"\n")
    for row in payload["records"]:
        print("FORENSIC_RECORD="+json.dumps(row,separators=(",",":"),allow_nan=False),flush=True)


if __name__ == "__main__":
    main()
