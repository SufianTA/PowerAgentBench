"""Replay published AC outputs against the publisher's checksum-pinned MATPOWER 8.0 sources."""
import argparse
from collections import defaultdict
import hashlib
from html.parser import HTMLParser
import io
import json
import math
from pathlib import Path
import re
import sys
from urllib.parse import urljoin
from urllib.request import urlopen

import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit import evaluate
from solver import solve

SITE = "https://powerarena.dev"
CASES = {
    "case9": ("case9", "ee50fc7bf9f6019c0f3a3bc94d20978cc667b08f695dc725d00dbd998b358623"),
    "case14": ("case14", "2ffc4e1b734ae6c5e92dbe68b4e36010ed695a4bbcc4d065c74c4fbc39fcf3c1"),
    "case118": ("case118", "bc2e6f22b4b9e776572885ee4b50e4f4ab2ee0c5577e9126e86d906f14c4b5f7"),
    "ACTIVSg2000": ("case_ACTIVSg2000", "8d00618de8fd10bf35a599f59d2deebfecd0d86e28fcff73219ad7c4ebab860b"),
}
COLUMNS = {"bus": ("vm_pu", "va_deg"), "gen": ("p_mw", "q_mvar"),
           "branch": ("p_from_mw", "q_from_mvar", "p_to_mw", "q_to_mvar")}


def download(url):
    with urlopen(url, timeout=45) as response:
        return response.read()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def normalize_bus_types(case):
    """Restate PV and PQ exactly as in the PowerArena methodology."""
    online = {int(g[0]) for g in case["gen"] if g[7] > 0}
    changes = []
    for b in case["bus"]:
        n, original = int(b[0]), int(b[1])
        kind = (2 if n in online else 1) if original in (1, 2) else original
        if kind != original:
            changes.append({"bus": n, "from": original, "to": kind})
            b[1] = kind
    return changes


def read_case(name):
    stem, expected = CASES[name]
    url = f"https://raw.githubusercontent.com/MATPOWER/matpower/8.0/data/{stem}.m"
    raw = download(url)
    if digest(raw) != expected:
        raise ValueError(f"Publisher input digest mismatch for {url}")
    source = re.sub(r"%[^\n]*", "", raw.decode())
    case = {"version": "2", "baseMVA": float(re.search(r"mpc\.baseMVA\s*=\s*([\d.]+)", source)[1])}
    for key in ("bus", "gen", "branch"):
        chunk = re.search(rf"mpc\.{key}\s*=\s*\[(.*?)\]", source, re.S)[1]
        case[key] = [[float(x) for x in row.split()] for row in chunk.split(";") if row.strip()]
    changes = normalize_bus_types(case)
    if len(changes) != (93 if name == "ACTIVSg2000" else 0):
        raise ValueError("Normalized bus count disagrees with the publisher")
    return case, {"url": url, "sha256": expected, "bus_types_restated": len(changes),
                  "bus_type_changes": changes}


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href", "")
            if href:
                self.links.add(href)


def fetch_bundle(root, name, profile):
    hashes, rows, schemas = {}, {}, {}
    raw = download(root + "summary.json")
    summary = json.loads(raw)
    if summary["contract"] != 1 or summary["analysis"] != "acpf" or summary["termination"] != "converged":
        raise ValueError(f"Reference did not supply a converged v1 AC run at {root}")
    if not summary["run_id"].startswith(name + ".") or not summary["run_id"].endswith("." + profile):
        raise ValueError("Reference summary identifies a different case/profile")
    hashes["summary.json"] = digest(raw)
    for key, columns in COLUMNS.items():
        filename = key + ".parquet"
        raw = download(root + filename)
        hashes[filename] = digest(raw)
        table = pq.ParquetFile(io.BytesIO(raw)).read(use_threads=False)
        if table.column_names != [key, *columns] or table.schema.field(key).type != pa.string():
            raise ValueError(f"Unexpected {key} schema: {table.schema}")
        for col in columns:
            if table.schema.field(col).type != pa.float64():
                raise ValueError(f"Unexpected type for {col}")
        items = table.to_pylist()
        rows[key] = {r[key]: r for r in items}
        if len(rows[key]) != len(items):
            raise ValueError(f"Repeated {key} IDs in published output")
        schemas[key] = table.schema
    return summary, rows, schemas, hashes


def project(name, case, result, audit):
    """Construct output from source identities and the candidate's solved state alone."""
    from identity import branch_ids, generator_ids

    idx = {int(n): i for i, n in enumerate(result["bus_ids"])}
    branch_labels = branch_ids(name, case["branch"])
    gen_labels = generator_ids(case)
    rows = {"bus": {}, "gen": {}, "branch": {}}
    mapping = {"bus": {}, "gen": {}, "branch": {}}
    for bus in case["bus"]:
        if int(bus[1]) == 4:
            continue
        n = int(bus[0])
        i = idx[n]
        rows["bus"][str(n)] = dict(bus=str(n), vm_pu=result["vm_pu"][i], va_deg=result["va_deg"][i])
        mapping["bus"][str(n)] = n
    for i, line in enumerate(case["branch"]):
        if line[10] <= 0:
            continue
        key = branch_labels[i]
        powers = [*result["branch_from_mva"][i], *result["branch_to_mva"][i]]
        rows["branch"][key] = {"branch": key, **dict(zip(COLUMNS["branch"], powers))}
        mapping["branch"][key] = {"matpower_row_1_based": i + 1,
                                  "from": int(line[0]), "to": int(line[1])}
    from generator_allocation import allocate_generators
    allocation = allocate_generators(case, result)
    for i, g in enumerate(case["gen"]):
        label = gen_labels[i]
        rows["gen"][label] = dict(gen=label, p_mw=allocation["pg_mw"][i], q_mvar=allocation["qg_mvar"][i])
        mapping["gen"][label] = {"bus": int(g[0]), "matpower_row_1_based": i + 1, "online": g[7] > 0}
    return rows, mapping



def by_bus(rows, gen_map):
    """Aggregate only after confirming complete, unique generator identity coverage."""
    if set(rows) != set(gen_map):
        raise ValueError(f"Generator membership mismatch: {len(rows)} table vs {len(gen_map)} source")
    groups = defaultdict(list)
    for ident, values in rows.items():
        if gen_map[ident]["online"]:
            groups[str(gen_map[ident]["bus"])].append(values)
    return {bus: {"gen": bus, **{col: math.fsum(g[col] for g in values) for col in COLUMNS["gen"]}}
            for bus, values in groups.items()}


def compare(expected, actual, base):
    field_errors = {}
    coverage = {}
    for key, cols in COLUMNS.items():
        missing = sorted(expected[key].keys() - actual[key].keys())
        extra = sorted(actual[key].keys() - expected[key].keys())
        common = sorted(expected[key].keys() & actual[key].keys())
        coverage[key] = {"joined": len(common), "expected": len(expected[key]),
                         "missing_count": len(missing), "extra_count": len(extra),
                         "missing_examples": missing[:5], "extra_examples": extra[:5]}
        for col in cols:
            peak = None
            worst_id = None
            for ident in common:
                delta = actual[key][ident][col] - expected[key][ident][col]
                if col == "va_deg":
                    delta = math.remainder(math.radians(delta), 2*math.pi)
                elif col != "vm_pu":
                    delta /= base
                if not math.isfinite(delta):
                    raise ValueError(f"Nonfinite {key} {ident} {col}")
                if peak is None or abs(delta) > peak:
                    peak, worst_id = abs(delta), ident
            field_errors[col] = {"max": peak, "element": worst_id,
                                 "unit": "rad" if col == "va_deg" else "pu"}
    return coverage, field_errors


def export(directory, case, result, audit, rows, mapping, schemas, run_id, source):
    directory.mkdir(parents=True, exist_ok=True)
    refbus = next(int(b[0]) for b in case["bus"] if int(b[1]) == 3)
    slack = next(g for g in audit["generation_by_bus"] if g["bus"] == refbus)
    losses = sum(f[0]+t[0] for f,t in zip(result["branch_from_mva"], result["branch_to_mva"]))
    summary = {"contract": 1, "run_id": run_id, "analysis": "acpf", "method": "newton-raphson",
               "termination": "converged", "iterations": result["iterations"],
               "reported_mismatch_pu": result["residual_inf_pu"], "reported_mismatch_norm": "inf",
               "losses_mw": losses, "slack_p_mw": slack["pg_mw"], "slack_q_mvar": slack["qg_mvar"]}
    (directory/"summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False))
    (directory/"mapping.json").write_text(json.dumps({"source": source, "id_mapping": mapping,
        "unit_reporting_policy": "MATPOWER PF allocation convention", "modeled_dispatch": True,
        "generation_by_bus": audit["generation_by_bus"]}, indent=2))
    for key in COLUMNS:
        table = pa.Table.from_pylist(list(rows[key].values()), schema=schemas[key])
        pq.write_table(table, directory / (key+".parquet"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", nargs="+", choices=CASES, default=list(CASES))
    args = parser.parse_args()
    records = []
    for name in args.cases:
        case, source = read_case(name)
        # MATPOWER reference bundles are published in the case results. Commercial
        # comparators are used only when public result-file links identify them.
        parser_links = Links()
        case_page = f"{SITE}/cases/{name}/"
        parser_links.feed(download(case_page).decode())
        linked = [urljoin(case_page, u) for u in parser_links.links]
        for profile in ("pf-basic-v1", "pf-qlim-v1"):
            limited = profile == "pf-qlim-v1"
            result = solve(case, tolerance=1e-8, max_iterations=50, enforce_q_limits=limited)
            audit = evaluate(case, result, limited) if result["converged"] else {}
            roots = [f"{SITE}/files/{name}.matpower.{profile}/"]
            roots += sorted({u.rsplit("/",1)[0]+"/" for u in linked if u.endswith("/summary.json")
                             and f".{profile}/" in u and any(s in u.lower() for s in (".psse.",".powerworld."))})
            for root in roots:
                record = {"case": name, "profile": profile, "source": source, "reference": root,
                          "candidate_audit": audit.get("passed", False),
                          "candidate_status": result["status"], "matched": False}
                records.append(record)
                summary, ref, schemas, hashes = fetch_bundle(root, name, profile)
                record.update(reference_run=summary["run_id"], reference_sha256=hashes)
                if audit.get("passed"):
                    rows, ids = project(name, case, result, audit)
                    unit_coverage, unit_errors = compare(ref, rows, case["baseMVA"])
                    reference_gen = by_bus(ref["gen"], ids["gen"])
                    offline = [g for g, attrs in ids["gen"].items() if not attrs["online"]]
                    record["offline_generators"] = {"count": len(offline)}
                    for label, source_rows in (("reference", ref), ("candidate", rows)):
                        record["offline_generators"][label + "_max_abs_pq_pu"] = max(
                            (abs(source_rows["gen"][g][c])/case["baseMVA"] for g in offline for c in COLUMNS["gen"]),
                            default=0.0
                        )
                    # Compare reconstructed bus totals, independently of any unit allocation.
                    solved_gen = {str(g["bus"]): {"p_mw": g["pg_mw"], "q_mvar": g["qg_mvar"]}
                                  for g in audit["generation_by_bus"]}
                    coverage, errors = compare({**ref, "gen": reference_gen}, {**rows, "gen": solved_gen},
                                               case["baseMVA"])
                    record["generator_unit_comparison"] = {c: unit_errors[c] for c in COLUMNS["gen"]}
                    record["generator_unit_counts"] = unit_coverage["gen"]
                    record["generator_score"] = "summed by bus"
                    complete = all(c["missing_count"] == c["extra_count"] == 0 for c in coverage.values())
                    record.update(coverage=coverage, max_errors=errors, complete_id_join=complete)
                    offline_ok = all(record["offline_generators"][s + "_max_abs_pq_pu"] <= 1e-4
                                     for s in ("reference", "candidate"))
                    record["matched"] = complete and offline_ok and all(v["max"] is not None and v["max"] <= 1e-4
                                                        for v in errors.values())
                    if complete and ".matpower." in root:
                        run_id = f"{name}.gridwork-acpf.{profile}"
                        export(Path("arena-bundles")/run_id, case,result,audit,rows,ids,schemas,run_id,source)
                print(json.dumps({k:v for k,v in record.items() if k != "source"}, allow_nan=False), flush=True)
    Path("arena-replay.json").write_text(json.dumps(records, indent=2, allow_nan=False))
    if any(not x["matched"] for x in records):
        raise SystemExit("At least one requested profile differs from its published output")


if __name__ == "__main__":
    main()
