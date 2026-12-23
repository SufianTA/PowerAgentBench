"""Grade first-pass outputs by externally curated injections and known AC completions."""
import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from generate import canon, network

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parents[1] / "lab_program" / "localization"
P, Q, VM, VA = "p_mw", "q_mvar", "vm_pu", "va_deg"
KIND = {"terminal_P": P, "terminal_Q": Q, "reported_Pg": P, "reported_Qg": Q}
PINS = {
    "inputs.json": "b23678415310a94e231e11ff80d6bd7967164f72d7222b11ccd6c2281860db29",
    "key.json": "c52e2375a4594d8907fa280bec7caac24194bfa408ca53ec0d288c3565183e94",
    "PREDICTIONS.json": "b69c3f8be4fce46da53743b52d4102417c67156894b8e1614e034d8b6fc4d3bd",
    "cross_root_inputs.json": "5d6d8f7425b7b98a0beff2e9ddcaf3d62c6e3979950c2b40ea668aa5eba5df07",
    "cross_root_key.json": "d50f8b577a9df9a2fc9c2f98328003c2338d2052b7de63ff97458a7bfd082c1e",
    "CROSS_ROOT_PREDICTIONS.json": "28fa2ccad9e50acb7631770034229558d8da8b27d1b724804f13621f7924e3a5",
}


def read(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[path.name]:
        raise ValueError(f"Frozen checksum differs for {path.name}")
    return json.loads(raw)


def flatten(state):
    values = {}
    for i, bus in enumerate(state["bus_ids"]):
        loc = "bus:" + str(bus)
        for q in (VM, VA):
            values[loc, q] = state[q][i]
        for q, val in zip((P, Q), state["generation_by_bus_mva"][i]):
            values[loc, q] = val
    for end in ("from", "to"):
        for i, pair in enumerate(state[f"branch_{end}_mva"], 1):
            for q, val in zip((P, Q), pair):
                values[f"branch:{i}:{end}", q] = val
    return values


def differs(q, x, y, base):
    delta = x - y
    if q == VA:
        delta = math.radians(math.remainder(delta, 360))
    elif q in (P, Q):
        delta /= base
    return abs(delta) > 1e-6


def difference(a, b, base):
    if a.keys() != b.keys():
        raise ValueError("Unaligned fields in admitted comparison")
    return {f for f in a if differs(f[1], a[f], b[f], base)}


def fields(items):
    return frozenset((v["location"], v["quantity"]) for v in items)


def render(values):
    return "|".join(loc + "/" + q for loc, q in sorted(values))


def grade(row, key, output):
    if row["id"] != output["id"] or key["id"] != row["id"]:
        raise ValueError("Input, prediction and key identifiers disagree")
    if output["implementation_cause"] != "unestablished":
        raise ValueError("Prediction made an unverified causal assertion")
    base = row["case"]["baseMVA"]
    gold = fields(key["planted_fields"])
    source = key["network"]
    ref_kind = key["reference_kind"]
    candidate = row["solution"]
    sets = output["repair_sets"]
    proposed = [fields(s["fields"]) for s in sets]
    unique = proposed[0] if len(proposed) == 1 else frozenset()
    witness = output["primary_witness"] or {}
    wloc, wq = witness.get("location"), witness.get("quantity")
    # A scheduled injection equation on a PQ bus is not a reported generator channel.
    witness_fields = {(wloc, KIND[wq])} if wq in KIND else set()
    naive = set()
    if key["decision"] == "inconsistent" and ref_kind == "bound":
        naive = difference(flatten(candidate), flatten(row["reference"]), base)
    for entry in sets:
        patched = flatten(candidate)
        ref = flatten(row["reference"])
        for f in entry["fields"]:
            addr = f["location"], f["quantity"]
            if f["candidate"] != patched[addr] or f["reference"] != ref[addr]:
                raise ValueError(f"Reported numerical edit differs from source data in {row['id']}")
            patched[addr] = f["reference"]
        roots = [False, True] if source == "fork" else [False]
        if not any(not difference(patched, flatten(network(source, low)[1]), base) for low in roots):
            raise ValueError(f"Proposed repair in {row['id']} failed independent full-state comparison")
    return {
        "id": row["id"], "network": source, "stratum": key["stratum"],
        "reference_kind": ref_kind, "expected_decision": key["decision"], "decision": output["decision"],
        "status": output["status"], "field_count": len(gold), "planted": render(gold),
        "witness_site": wloc or "", "witness_quantity": wq or "", "witness_site_hit": bool(wloc in {a for a, q in gold}),
        "witness_channel_comparable": bool(witness_fields),
        "witness_exact_set": bool(gold and gold == witness_fields),
        "product_exact_set": bool(gold and gold == unique), "product_exact_sites": bool(gold and unique and
             {a for a, q in gold} == {a for a, q in unique}),
        "product_field_hits": len(unique & gold), "product_extra_fields": len(unique - gold),
        "product_all_repairs": " OR ".join(render(s) for s in proposed),
        "validated_repairs": len(sets), "naive_set": render(naive),
        "naive_exact_set": bool(gold and gold == naive), "naive_extra_fields": len(naive-gold),
        "naive_field_hits": len(naive & gold), "replays": output["restoration_evaluations"],
    }


def aggregate(rows):
    return {
        "n": len(rows), "decisions_correct": sum(r["decision"] == r["expected_decision"] for r in rows),
        "witness_site_hit": sum(r["witness_site_hit"] for r in rows),
        "witness_comparable": sum(r["witness_channel_comparable"] for r in rows),
        "witness_exact_set": sum(r["witness_exact_set"] for r in rows),
        "product_exact_set": sum(r["product_exact_set"] for r in rows),
        "product_exact_sites": sum(r["product_exact_sites"] for r in rows),
        "product_extra_fields": sum(r["product_extra_fields"] for r in rows),
        "product_field_hits": sum(r["product_field_hits"] for r in rows),
        "product_rows_with_repairs": sum(r["validated_repairs"] > 0 for r in rows),
        "independently_validated_repairs": sum(r["validated_repairs"] for r in rows),
        "naive_exact_set": sum(r["naive_exact_set"] for r in rows),
        "naive_extra_fields": sum(r["naive_extra_fields"] for r in rows),
        "naive_field_hits": sum(r["naive_field_hits"] for r in rows),
        "replays": sum(r["replays"] for r in rows),
        "status_counts": dict(sorted(Counter(r["status"] for r in rows).items())),
    }


def score(name, inputs, key, report):
    identifiers = [r["id"] for r in inputs]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError(f"Repeated identifier in {name}")
    if report["input_sha256"] != hashlib.sha256(canon(inputs) + b"\n").hexdigest():
        raise ValueError(f"Report batch digest disagrees in {name}")
    by_id = {r["id"]: r for r in report["rows"]}
    if len(by_id) != len(report["rows"]) or set(by_id) != set(identifiers) or len(inputs) != len(key):
        raise ValueError(f"Unexpected prediction inventory in {name}")
    rows = [grade(x, k, by_id[x["id"]]) for x, k in zip(inputs, key)]
    summary = {"overall": aggregate(rows), "by_stratum": {}, "identifiable_by_network": {}}
    for s in sorted({r["stratum"] for r in rows}):
        summary["by_stratum"][s] = aggregate([r for r in rows if r["stratum"] == s])
    identifiable = [r for r in rows if r["stratum"] in {"single", "joint", "common_single", "common_joint", "missing_value_single"}]
    for n in sorted({r["network"] for r in identifiable}):
        summary["identifiable_by_network"][n] = aggregate([r for r in identifiable if r["network"] == n])
    return rows, summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--panels", type=Path, default=HERE)
    parser.add_argument("--reports", type=Path, default=REPORTS)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    summary = {}
    for name, prefix, fname in (("primary", "", "PREDICTIONS.json"),
                               ("cross_root", "cross_root_", "CROSS_ROOT_PREDICTIONS.json")):
        rows, summary[name] = score(name, read(args.panels / (prefix + "inputs.json")),
                                    read(args.panels / (prefix + "key.json")), read(args.reports / fname))
        with (args.output / (name + "_scores.csv")).open("w", newline="", encoding="utf-8") as out:
            writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    with (args.output / "score.json").open("w", encoding="utf-8", newline="\n") as out:
        out.write(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
