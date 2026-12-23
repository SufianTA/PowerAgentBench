"""Localize public solver-output differences, preserving release identity and missing evidence.

The comparison is relative to the published MATPOWER result, not a commercial-reference grade.
"""
import collections
import concurrent.futures
import hashlib
import json
import math
from pathlib import Path
import sys
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from replay import SITE, COLUMNS, read_case, fetch_bundle, by_bus, download
from identity import generator_ids
from inventory import inventory

THRESHOLD = 1e-4
PROFILES = ("pf-basic-v1", "pf-qlim-v1")


def compare_fields(reference, rows, base):
    fields, missing, extra = {}, {}, {}
    for table, columns in COLUMNS.items():
        a, b = reference[table], rows[table]
        missing[table], extra[table] = len(a.keys()-b.keys()), len(b.keys()-a.keys())
        common = sorted(a.keys() & b.keys())
        for col in columns:
            differences = []
            for key in common:
                delta = b[key][col] - a[key][col]
                if col == "va_deg":
                    delta = math.remainder(math.radians(delta), 2*math.pi)
                elif col != "vm_pu":
                    delta /= base
                if not math.isfinite(delta):
                    raise ValueError(f"Nonfinite quantity {table}/{key}/{col}")
                differences.append((abs(delta), key, delta))
            bad = sorted((x for x in differences if x[0] > THRESHOLD), reverse=True)
            fields[col] = {"max":max((x[0] for x in differences), default=None),
                           "count":len(bad), "compared":len(common),
                           "examples":[{"id":k,"signed_delta":d} for _,k,d in bad[:3]]}
    complete = not any(missing.values()) and not any(extra.values())
    return {"match":complete and all(f["count"] == 0 and f["compared"] for f in fields.values()),
            "complete":complete, "missing":missing, "extra":extra, "fields":fields}


def fetch(run):
    name, solver, profile = run.split(".")
    root = f"{SITE}/files/{run}/"
    raw = download(root+"summary.json")
    summary = json.loads(raw)
    if summary.get("run_id") != run:
        raise ValueError("Bundle identity mismatch")
    status = summary.get("termination")
    if status != "converged":
        return status, None, {"summary.json":hashlib.sha256(raw).hexdigest()}
    _, rows, _, hashes = fetch_bundle(root, name, profile)
    return status, rows, hashes


def align(rows, gen_map):
    missing = sorted(gen_map.keys()-rows["gen"].keys())
    extra = sorted(rows["gen"].keys()-gen_map.keys())
    if missing or extra:
        return None, {"missing_gen_ids":missing[:10],"extra_gen_ids":extra[:10],
                      "missing_count":len(missing),"extra_count":len(extra)}
    offline = [k for k in gen_map if not gen_map[k]["online"]]
    offmax = max((abs(rows["gen"][k][c]) for k in offline for c in COLUMNS["gen"]), default=0.)
    return {**rows,"gen":by_bus(rows["gen"],gen_map)}, {"offline_max_mw_or_mvar":offmax}


def audit_case(name, run_ids):
    case, source = read_case(name)
    gen_map = {uid: {"bus":int(case["gen"][i][0]), "online":case["gen"][i][7]>0}
               for i,uid in generator_ids(case).items()}
    base = case["baseMVA"]
    ref = {}
    for profile in PROFILES:
        _, rows, hashes = fetch(f"{name}.matpower.{profile}")
        ref[profile] = (align(rows,gen_map)[0], rows, hashes)
    discrimination = compare_fields(ref[PROFILES[0]][0], ref[PROFILES[1]][0], base)
    def inspect(run):
        _, solver, profile = run.split(".")
        info = {"case":name,"solver":solver,"profile":profile,"url":f"{SITE}/files/{run}/summary.json"}
        try:
            status, raw, hashes = fetch(run) if solver != "matpower" else ("converged",ref[profile][1],ref[profile][2])
            info.update(termination=status, file_hashes=hashes)
            if raw is None:
                return {**info,"result":"not_converged"}
            rows, details = align(raw,gen_map)
            info.update(details)
            if rows is None:
                return {**info,"result":"identity_mismatch"}
            target = compare_fields(ref[profile][0],rows,base)
            opposite = PROFILES[1] if profile == PROFILES[0] else PROFILES[0]
            alternate = compare_fields(ref[opposite][0],rows,base)
            units = compare_fields(ref[profile][1],raw,base)["fields"]
            offline_ok = details["offline_max_mw_or_mvar"]/base <= THRESHOLD
            info.update(comparison=target, alternate_profile_matches=alternate["match"] and offline_ok,
                        unit_q_differences=units["q_mvar"]["count"], unit_p_differences=units["p_mw"]["count"])
            if target["match"] and offline_ok:
                reason = "match"
            elif not target["complete"]:
                reason = "identity_mismatch"
            elif not offline_ok:
                reason = "offline_output"
            elif alternate["match"] and not discrimination["match"]:
                reason = "matches_opposite_profile"
            else:
                reason = "field_difference"
            return {**info,"result":reason}
        except (OSError, ValueError, TypeError, KeyError) as exc:
            return {**info,"result":"unavailable","error":str(exc)}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        return {"source":source, "profiles_distinguishable":not discrimination["match"],
                "runs":list(pool.map(inspect,run_ids))}


if __name__ == "__main__":
    data = {"reference":"PowerArena published MATPOWER, same release input", "power_tolerance_pu":THRESHOLD,
            "angle_tolerance_rad":THRESHOLD, "cases":{}}
    for name, runs in inventory()["cases"].items():
        data["cases"][name] = audit_case(name,runs)
        print(name, collections.Counter(r["result"] for r in data["cases"][name]["runs"]), flush=True)
    records = [r for case in data["cases"].values() for r in case["runs"]]
    print("SUMMARY",json.dumps({"count":len(records),"solvers":len(set(r["solver"] for r in records)),
          "counts":dict(collections.Counter(r["result"] for r in records)),
          "discriminating_cases":[k for k,v in data["cases"].items() if v["profiles_distinguishable"]],
          "opposite_profile":[[r["case"],r["solver"],r["profile"]] for r in records if r["result"]=="matches_opposite_profile"],
          "generator_allocation_only":[[r["case"],r["solver"],r["profile"]] for r in records if r["result"]=="match" and (r["unit_q_differences"] or r["unit_p_differences"])]}),flush=True)
    for r in records:
        counts = {k:f["count"] for k,f in r.get("comparison",{}).get("fields",{}).items() if f["count"]}
        peaks = {k:{"max":f["max"],"example":f["examples"][0]["id"]} for k,f in r.get("comparison",{}).get("fields",{}).items() if f["count"]}
        print("RUN_RECORD",json.dumps({"case":r["case"],"profile":r["profile"],"solver":r["solver"],
              "result":r["result"],"url":r["url"],"unit_p":r.get("unit_p_differences"),
              "unit_q":r.get("unit_q_differences"),"field_counts":counts,"peaks":peaks,
              "summary_sha256":r.get("file_hashes",{}).get("summary.json")}),flush=True)
    Path("public-diagnostics.json").write_text(json.dumps(data,allow_nan=False,separators=(",",":")))
    if not records or any(r["result"]=="unavailable" for r in records):
        raise SystemExit("Evidence incomplete: see public-diagnostics.json")
