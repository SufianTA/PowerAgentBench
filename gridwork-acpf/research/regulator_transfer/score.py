"""Score complete, fixed-design paired runs. Uses Python's standard library."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path


def ratio(n, d):
    return n / d if d else None


def key(r):
    return r["case"], r["load"], r["q_width"]


def gate(r):
    arm = r["freeze"]
    return not arm or arm["status"] != "converged" or not arm["audit"]["passed"]


def confusion(rows, flag):
    counts = dict(tp=0, fp=0, tn=0, fn=0)
    for row in rows:
        positive, alert = row["primary_label"], bool(flag(row))
        counts[{(True, True): "tp", (False, True): "fp", (False, False): "tn", (True, False): "fn"}[positive, alert]] += 1
    tp, fp, tn, fn = (counts[k] for k in ("tp", "fp", "tn", "fn"))
    return {**counts, "n": len(rows), "alerts": tp+fp, "sensitivity": ratio(tp,tp+fn),
            "precision": ratio(tp,tp+fp), "specificity": ratio(tn,tn+fp)}


def work(rows):
    totals = Counter()
    for r in rows:
        basic = r.get("basic") or {}
        common = basic.get("linear_solves", 0)
        freeze = (r.get("freeze") or {}).get("incremental_linear_solves",0)
        release = (r.get("release") or {}).get("incremental_linear_solves",0)
        totals["basic"] += common
        totals["always_release"] += common + release
        totals["always_both"] += common + freeze + release
        totals["postsolve_gate"] += common + freeze + (release if gate(r) else 0)
        totals["freeze_only"] += common + freeze
        totals["first_order_additional_factorizations"] += (r.get("forecast") or {}).get("linear_solves",0)
    return dict(totals)


def score(record):
    rows = record["rows"]
    names = sorted(record["sources"])
    expected = {(n, load, width) for n in names for load in (.8,1,1.15,1.3) for width in (1,.5)}
    if {key(r) for r in rows} != expected or len(rows) != len(expected):
        raise ValueError("Missing, duplicate or unexpected scenario rows")
    known = [r for r in rows if r["primary_label"] is not None]
    available = [r for r in known if r["forecast"] and r["forecast"]["status"] == "ok"]
    screens = {name: confusion(available, lambda r: r["forecast"][name]) for name in
               ("any_limit","multiple_limits","first_order")}
    all_native = [r for r in rows if r["load"] == r["q_width"] == 1.]
    ranked = {}
    budget = screens["first_order"]["alerts"]
    for label, fields in {"count_then_excess": ("n_initial","max_initial_excess_pu"),
                          "excess_only": ("max_initial_excess_pu",)}.items():
        ordered = sorted(available, key=lambda r: tuple(-r["forecast"][f] for f in fields) + key(r))
        flagged = {key(r) for r in ordered[:budget]}
        ranked[label] = confusion(available, lambda r: key(r) in flagged)
    templates = {}
    for case in names:
        case_rows = [r for r in rows if r["case"] == case]
        paired = [r for r in case_rows if r["primary_label"] is not None]
        usable = [r for r in available if r["case"] == case]
        templates[case] = {"attempted":len(case_rows),"paired":len(paired),"positive":sum(r["primary_label"] for r in paired),
            "first_order":confusion(usable,lambda r:r["forecast"]["first_order"]),
            "gate":confusion(paired,gate),"outcomes":dict(Counter(r["status"] for r in case_rows)),
            "max_vm_pu":max((r["difference"]["max_vm_pu"] for r in paired), default=None)}
    positives_on = [n for n in names if templates[n]["positive"]]
    sens = screens["first_order"]["sensitivity"]
    reduction = ratio(screens["any_limit"]["alerts"] - budget, screens["any_limit"]["alerts"])
    passes = sens is not None and sens >= .9 and reduction is not None and reduction >= .25 and len(positives_on) >= 2
    return {"partition":record["partition"],"attempted":len(rows),"paired":len(known),
            "comparable_forecasts":len(available), "statuses":dict(Counter(r["status"] for r in rows)),
            "failure_reasons":[dict(case=r["case"],load=r["load"],width=r["q_width"],status=r["status"],
                                    basic=(r["basic"] or {}).get("status"),freeze=(r["freeze"] or {}).get("status"),
                                    release=(r["release"] or {}).get("status")) for r in rows if r["primary_label"] is None],
            "templates":templates,"positive_templates":positives_on,"presolve":screens,
            "gate":confusion(known,gate),"matched_budget":ranked,"alert_reduction":reduction,
            "meets_prespecified_hurdle":bool(passes), "work_all_attempts":work(rows),"work_paired":work(known),
            "gate_requests_after_basic":sum(bool(r["freeze"]) and gate(r) for r in rows),
            "release_not_usable_after_gate":sum(bool(r["freeze"]) and gate(r) and
                (not r["release"] or not (r["release"]["audit"] or {}).get("passed")) for r in rows),
            "gate_cleared_unknown":sum(bool(r["freeze"]) and not gate(r) and r["primary_label"] is None for r in rows),
            "native":{"attempted":len(all_native),"paired":sum(r["primary_label"] is not None for r in all_native),
                      "positive":sum(r["primary_label"] is True for r in all_native)},
            "misses":[list(key(r)) for r in available if r["primary_label"] and not r["forecast"]["first_order"]]}


def write_table(rows, path):
    fields = ["network","load","q_width","outcome","primary_positive","first_order","any_limit","multiple_limits",
              "initial_breaches","max_vm_gap_pu","max_terminal_gap_pu","postsolve_review","freeze_status","release_status"]
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        for r in rows:
            f, d = r["forecast"] or {}, r["difference"] or {}
            writer.writerow([*key(r),r["status"],r["primary_label"],f.get("first_order"),f.get("any_limit"),
                             f.get("multiple_limits"),f.get("n_initial"),d.get("max_vm_pu"),d.get("max_terminal_pq_pu"),
                             gate(r) if r["freeze"] else None,(r["freeze"] or {}).get("status"),(r["release"] or {}).get("status")])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--csv",type=Path)
    args = p.parse_args()
    record = json.loads(args.report.read_bytes())
    output = score(record)
    args.out.write_text(json.dumps(output,indent=2,allow_nan=False))
    if args.csv:
        write_table(record["rows"], args.csv)
    print(output["partition"],output["presolve"],output["gate"],output["statuses"])
