"""Compare a source-bound hosted RTS-73 receipt to the independently solved AC control."""
import argparse
from collections import defaultdict
from decimal import Decimal
import gzip
import hashlib
from itertools import permutations
import json
import math
from pathlib import Path
import re


SOURCE = "40151bd64b6616cb99ac9b1279102f5bb7bbd47761c98af63bdc8e5f610cabdd"
EVIDENCE = "4e0fd2b4eed5aedffbce28f57e727a9cc9047118e137d2451f850f8f84b28c40"
TERMINALS = ("p_from_mw", "q_from_mvar", "p_to_mw", "q_to_mvar")


def read_reference(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EVIDENCE:
        raise ValueError("Expected the registered native evidence archive")
    evidence = json.loads(gzip.decompress(raw))
    if evidence["derived_input_hashes"]["rts73_redispatched.m"] != SOURCE or not evidence["checks"]["passes"]:
        raise ValueError("Native case identity or feasibility check failed")
    return evidence


def groups(table, pattern, source_keys):
    actual = defaultdict(list)
    for key, row in table.items():
        m = pattern.fullmatch(key)
        if not m:
            raise ValueError("Unrecognized source ID in hosted table: " + key)
        if not all(math.isfinite(v) for v in row.values()):
            raise ValueError("Non-finite table value")
        actual[m[1]].append((key, row))
    if set(actual) != set(source_keys) or any(len(actual[k]) != len(src) for k, src in source_keys.items()):
        raise ValueError("Incomplete source identity or multiplicity")
    return actual


def electrical(host, ref, case):
    buses = host["bus"]
    ids = [str(i) for i in ref["bus_ids"]]
    if set(buses) != set(ids):
        raise ValueError("Missing or unexpected external bus")
    slack, = [str(int(b[0])) for b in case["bus"] if b[1] == 3]
    ref_angle = ref["va"][ids.index(slack)]
    host_angle = buses[slack]["va_deg"]
    if any(not math.isfinite(row[k]) for row in buses.values() for k in ("vm_pu", "va_deg")):
        raise ValueError("Non-finite bus voltage")
    vm = max(abs(buses[k]["vm_pu"] - v) for k, v in zip(ids, ref["vm"], strict=True))
    va = max(abs(math.remainder((buses[k]["va_deg"]-host_angle) - (v-ref_angle), 360))
             for k, v in zip(ids, ref["va"], strict=True))
    lines = defaultdict(list)
    for i, (f, t) in enumerate(ref["branches"]):
        lines[f"{f}-{t}"].append(i)
    measured = groups(host["branch"], re.compile(r"(\d+-\d+)(?:-\d+)?"), lines)
    terminal = 0.0
    ambiguous = []
    for key, indices in lines.items():
        i = indices[0]
        if any(case["branch"][j] != case["branch"][i] or ref["terminal"][j] != ref["terminal"][i]
               for j in indices[1:]):
            ambiguous.append(key)
            continue
        # For identical parallels each permutation yields the same numerical
        # contrast. Preserve both ends and compare each measured circuit.
        for label, row in measured[key]:
            terminal = max(terminal, *(abs(row[k]-v) for k,v in zip(TERMINALS,ref["terminal"][i],strict=True)))
    units = defaultdict(list)
    for i, b in enumerate(ref["gen_bus"]):
        units[str(b)].append(i)
    gens = groups(host["gen"], re.compile(r"bus-(\d+)(?:-\d+)?"), units)
    aggregate = 0.0
    for bus, unit_ids in units.items():
        for col, field in enumerate(("p_mw","q_mvar")):
            total = math.fsum(row[field] for _,row in gens[bus])
            target = math.fsum(ref["gen"][i][col] for i in unit_ids)
            aggregate = max(aggregate, abs(total-target))
    base = case["baseMVA"]
    return {"max_vm_pu":vm, "max_relative_angle_deg":va, "max_assessed_terminal_mw_or_mvar":terminal,
            "max_bus_generation_mw_or_mvar":aggregate, "ambiguous_parallel_groups":ambiguous,
            "compared_branch_rows":sum(len(ix) for key,ix in lines.items() if key not in ambiguous),
            "electrical_match":None if ambiguous else max(vm,terminal/base,aggregate/base)<=1e-6 and va<=1e-5}


def bus123(host, evidence, pf):
    case = evidence["original"]
    indices = [i for i,r in enumerate(case["gen"]) if r[0]==123 and r[7]>0]
    if indices != [30,31,32]:
        raise ValueError("Unexpected original bus-123 sources")
    seen = {k:row["q_mvar"] for k,row in host["gen"].items() if re.fullmatch(r"bus-123(?:-\d+)?",k)}
    if len(seen)!=len(indices) or not all(math.isfinite(x) for x in seen.values()):
        raise ValueError("Cannot establish measured bus 123 generation")
    total = sum(Decimal(str(v)) for v in seen.values())
    bounds = [(Decimal(str(case["gen"][i][4])),Decimal(str(case["gen"][i][3]))) for i in indices]
    lo = max(bounds[-1][0], total-sum(u for l,u in bounds[:-1]))
    hi = min(bounds[-1][1], total-sum(l for l,u in bounds[:-1]))
    feasible = lo <= hi
    # Hosted labels carry a bus prefix, but their suffix need not be the
    # original MATPOWER generator row. Keep identity unassessed. As a
    # conditional diagnostic, enumerate all three-unit assignments preserving
    # the non-reference PG schedule within the registered 1e-6 pu tolerance.
    p_tol=case["baseMVA"]*1e-6
    assignments=[labels for labels in permutations(seen) if all(
        abs(host["gen"][label]["p_mw"]-evidence["state"]["gen"][i][0]) <= p_tol
        for i,label in zip(indices,labels,strict=True))]
    candidates=sorted({seen[labels[-1]] for labels in assignments})
    return {"reported_unit_q_mvar":seen, "measured_bus_total_mvar":str(total),
            "source_row33_interval_mvar":[str(lo),str(hi)] if feasible else None,
            "recorded_total_admits_unit_boxes":feasible, "source_row33_q_mvar":None,
            "identity_basis":"archive table lacks an independently authenticated source-row map",
            "assignments_consistent_with_fixed_pg":len(assignments),"fixed_pg_tolerance_mw":p_tol,
            "row33_q_candidates_if_pg_schedule_preserved_mvar":candidates,
            "native_opf_row33_q_mvar":evidence["state"]["gen"][32][1],
            "native_pf_row33_q_mvar":pf["gen"][32][1]}


def score(record, evidence):
    if (record["source_sha256"] != SOURCE or record["source_bytes"] != 49873 or
            record["profile"] != "pf-qlim-v1" or record["counts"] != {"bus":73,"branch":120,"gen":99}):
        raise ValueError("Unexpected input, network counts or profile")
    pf, = [r["state"] for r in evidence["observations"] if r["arm"]=="matpower" and
           r["limits"]==1 and r["reverse"]==0 and r["status"]=="assessed"]
    result = {}
    for engine, row in record["engines"].items():
        if row.get("status")!="verified" or row.get("termination")!="converged":
            result[engine]={"assessed":False,"reason":"missing verified converged output"}
            continue
        result[engine] = {}
        for name, reference in (("against_opf", evidence["state"]),("against_limited_matpower",pf)):
            try:
                result[engine][name] = electrical(row, reference, evidence["original"])
            except (ValueError,KeyError) as exc:
                result[engine][name] = {"electrical_match":None,"reason":str(exc)}
        try:
            result[engine]["bus123"] = bus123(row,evidence,pf)
        except (KeyError,ValueError) as exc:
            result[engine]["bus123"] = {"reason":str(exc)}
    return result


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("ledger", type=Path)
    cli.add_argument("evidence", type=Path, help="redispatch_control/evidence.json.gz at the RTS-73 study release")
    args=cli.parse_args()
    data=json.loads(args.ledger.read_bytes())
    record=data["records"].get("rts73_redispatched")
    result=score(record,read_reference(args.evidence)) if record else {"assessed":False,"reason":"no RTS-73 receipt"}
    print(json.dumps(result,allow_nan=False,indent=2))
