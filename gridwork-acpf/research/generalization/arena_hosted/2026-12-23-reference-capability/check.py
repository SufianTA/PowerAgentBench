"""Inspect a PowerArena download privately and replay the sanitized study ledger."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
from zipfile import ZipFile


ENGINES = ("matpower", "pandapower")
FIELDS = {"bus": ("vm_pu", "va_deg"),
          "branch": ("p_from_mw", "q_from_mvar", "p_to_mw", "q_to_mvar"),
          "gen": ("p_mw", "q_mvar")}
HASHES = {
    "ref_offline_first": "440a568e6aefbe78f8862ca6dc94fecfd619e20c7b0bc716798148071cde1d63",
    "ref_online_first": "1164d74015dd2bbac9c120f14acdc3aded95cc3c8c1497a1bf56a85663952703",
    "q30_ab": "b7bd69898923bb81519f8f0bf178037d1d0a53a1705bdcc04a46378704b9f742",
    "q30_ba": "fd406d9bc94f1e3aa7b91977170b849ef41e497cd26db031a628e8e05db80275",
    "rts73_redispatched": "40151bd64b6616cb99ac9b1279102f5bb7bbd47761c98af63bdc8e5f610cabdd",
}
BYTES = {"ref_offline_first": 577, "ref_online_first": 576, "q30_ab": 377, "q30_ba": 377,
         "rts73_redispatched": 49873}
EXPECTED_Q30 = {"vm_pu": 1.0316407745153529, "va_deg": 5.562584150579374,
                "terminal": [-40.0, -10.713075057054766, 40.0, 15.000000000000036]}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def angle_difference(a, b):
    return abs(math.remainder(a - b, 360.0))


def check_recomputed(now, stored, path="results"):
    """Preserve discrete decisions; permit only last-place drift in derived floats."""
    if isinstance(now, dict):
        require(isinstance(stored,dict) and now.keys()==stored.keys(), f"Different fields at {path}")
        for k in now:
            check_recomputed(now[k],stored[k],f"{path}.{k}")
    elif isinstance(now, float):
        require(type(stored) in (int,float) and math.isclose(now,stored,rel_tol=1e-14,abs_tol=1e-12),
                f"Different measurement at {path}")
    else:
        require(type(now) is type(stored) and now == stored, f"Different result at {path}")


def extract(path):
    """Whitelist archive fields. Guest URLs and job identifiers stay in the private ZIP."""
    with ZipFile(path) as z:
        report = json.loads(z.read("report.json"))
        manifest = json.loads(z.read("manifest.json"))
        upload = report["upload"]
        name, = [n for n, sha in HASHES.items() if sha == upload["sha256"]]
        require(report["cases"][0]["source_sha256"] == HASHES[name], "Input hash mismatch")
        if name in BYTES:
            require(upload["bytes"] == BYTES[name], "Input byte count mismatch")
        profile = "pf-basic-v1" if name.startswith("ref_") else "pf-qlim-v1"
        require(manifest["profile"] == profile, "Unexpected analysis profile")
        record = {"name": name, "source_sha256": HASHES[name], "source_bytes": upload["bytes"],
                  "profile": profile, "archive_sha256": digest(path.read_bytes()),
                  "generated": manifest["generated"], "counts": report["cases"][0]["counts"],
                  "powerio": report["provenance"]["powerio"], "engines": {}}
        for eng in ENGINES:
            runs = [row for row in report["runs"] if row["solver"] == eng and row["profile"] == profile]
            require(len(runs) <= 1, "Non-unique solver entry")
            item = record["engines"][eng] = {"present": bool(runs)}
            if not runs:
                continue
            row = runs[0]
            for key in ("status", "termination", "solver_version", "iterations"):
                item[key] = row.get(key)
            if item.get("termination") != "converged":
                continue
            for table, fields in FIELDS.items():
                filename = f"{eng}/{table}.csv"
                if filename not in z.namelist():
                    continue
                rows = list(csv.DictReader(io.StringIO(z.read(filename).decode("utf-8-sig"))))
                values = {r[table]: {k: float(r[k]) for k in fields} for r in rows}
                require(len(values) == len(rows), "Duplicate source ID")
                require(all(math.isfinite(v) for r in values.values() for v in r.values()), "Non-finite value")
                item[table] = values
    return record


def physical_units(name, gen):
    if name.startswith("ref_"):
        if set(gen) != {"bus-1","bus-1-2","bus-2-2"}:
            return None
        ids = ["bus-1", "bus-1-2"]
        if name == "ref_online_first":
            ids.reverse()
        return dict(zip(("offline", "online_ref", "online_pv"), [gen[k] for k in ids + ["bus-2-2"]], strict=True))
    if name.startswith("q30_"):
        # The hosted runner called the single bus-1 unit bus-1-2. The fixture
        # has exactly one unit at that bus, so either observed/source spelling
        # is unambiguous when both distinct bus-2 units are also present.
        slack = set(gen) - {"bus-2-2","bus-2-3"}
        if len(gen) != 3 or slack not in ({"bus-1"},{"bus-1-2"}):
            return None
        ids = ["bus-2-2", "bus-2-3"]
        if name == "q30_ba":
            ids.reverse()
        units = {a: gen[k] for a,k in zip(("A","B"),ids,strict=True)}
        return {"slack": gen[next(iter(slack))], **units}
    return gen


def assessable(item):
    return (item.get("status") == "verified" and item.get("termination") == "converged"
            and all(t in item for t in FIELDS))


def compare(name_a, a, name_b, b):
    if not assessable(a) or not assessable(b):
        return {"available": False}
    out = {}
    for table, cols in FIELDS.items():
        x, y = a[table], b[table]
        if table == "gen":
            x, y = physical_units(name_a, x), physical_units(name_b, y)
            if x is None or y is None:
                out["gen_unassessed"] = "Unrecognized generator IDs for the frozen source-row mapping"
                continue
        require(set(x) == set(y) and x, f"Unmatched {table} identifiers")
        for col in cols:
            out[col] = max(angle_difference(x[k][col], y[k][col]) if col == "va_deg"
                           else abs(x[k][col] - y[k][col]) for k in x)
        if table == "bus":
            ref = "113" if name_a == "rts73_redispatched" else "1"
            out["relative_va_deg"] = max(angle_difference(x[k]["va_deg"] - x[ref]["va_deg"],
                y[k]["va_deg"] - y[ref]["va_deg"]) for k in x)
    return out


def outcomes(records):
    contrasts = {}
    q_limits = {}
    ref_physics = {}
    excluded = {}
    def contrast(na,ea,nb,eb):
        if na+"."+ea in excluded or nb+"."+eb in excluded:
            return {"available":False,"reason":"An engine failed source coordinate checks"}
        try:
            return compare(na,records[na]["engines"][ea],nb,records[nb]["engines"][eb])
        except ValueError as e:
            return {"available":False,"reason":str(e)}
    for name, rec in records.items():
        require(rec["name"] == name and rec["source_sha256"] == HASHES[name], "Unexpected receipt source")
        for eng, item in rec["engines"].items():
            if not assessable(item):
                continue
            if any(len(item[t]) != rec["counts"][t] for t in FIELDS):
                excluded[name+"."+eng] = "Incomplete source rows"
                continue
            if name.startswith("ref_") or name.startswith("q30"):
                expected_bus = {"1","2","3"} if name.startswith("ref_") else {"1","2"}
                expected_branch = {"1-2","2-3","1-3"} if name.startswith("ref_") else {"1-2"}
                if set(item["bus"]) != expected_bus or set(item["branch"]) != expected_branch:
                    excluded[name+"."+eng] = "Source bus or oriented branch identity changed"
                    continue
            if name.startswith("q30_"):
                units = physical_units(name,item["gen"])
                if units is None:
                    q_limits[name+"."+eng] = {"unassessed":"Unrecognized source generator IDs"}
                    continue
                bus = item["bus"]["2"]
                flow = [item["branch"]["1-2"][f] for f in FIELDS["branch"]]
                total = sum(units[k]["q_mvar"] for k in ("A","B"))
                gaps = {"vm_pu": abs(bus["vm_pu"]-EXPECTED_Q30["vm_pu"]),
                        "relative_angle_deg": angle_difference(bus["va_deg"] - item["bus"]["1"]["va_deg"], EXPECTED_Q30["va_deg"]),
                        "max_terminal_mw_or_mvar": max(abs(a-b) for a,b in zip(flow,EXPECTED_Q30["terminal"],strict=True)),
                        "q_total_mvar": abs(total - 45.0),
                        "max_machine_q_mvar": max(abs(units["A"]["q_mvar"]-5),abs(units["B"]["q_mvar"]-40)),
                        "max_scheduled_machine_p_mw":max(abs(units["A"]["p_mw"]-15),abs(units["B"]["p_mw"]-25))}
                q_limits[name+"."+eng] = {"units": units, "total_mvar": total, "reference_gaps": gaps,
                    "electrical_match": gaps["vm_pu"]<=1e-8 and gaps["relative_angle_deg"]<=1e-6
                        and gaps["max_terminal_mw_or_mvar"]<=1e-5 and gaps["q_total_mvar"]<=1e-5,
                    "unit_q_match": gaps["max_machine_q_mvar"]<=1e-5 if gaps["max_scheduled_machine_p_mw"]<=1e-5 else None,
                    "unit_identity_consistent_with_scheduled_p":gaps["max_scheduled_machine_p_mw"]<=1e-5}
            elif name.startswith("ref_"):
                if physical_units(name,item["gen"]) is None:
                    ref_physics[name+"."+eng] = {"unassessed":"Unrecognized source generator IDs"}
                else:
                    from ref_physics import evaluate
                    ref_physics[name+"."+eng] = evaluate(name,item)
        contrasts[name+".between_engines"] = contrast(name,ENGINES[0],name,ENGINES[1])
    for first, second in (("ref_offline_first","ref_online_first"),("q30_ab","q30_ba")):
        if first in records and second in records:
            for eng in ENGINES:
                contrasts[first+".vs."+second+"."+eng] = contrast(first,eng,second,eng)
    return {"comparisons": contrasts, "reactive_limit_reference": q_limits,
            "reference_bus_physics": ref_physics, "unassessed_coordinates":excluded}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("ledger", type=Path)
    cli.add_argument("--archives", type=Path, nargs="+", help="Private original result ZIPs")
    cli.add_argument("--collect", action="store_true", help="Create new sanitized ledger from the supplied private ZIPs")
    args = cli.parse_args()
    recs = {}
    for path in args.archives or []:
        row = extract(path)
        require(row["name"] not in recs, "Duplicate submitted input")
        recs[row["name"]] = row
    if args.collect:
        require(recs, "No archived results")
        with args.ledger.open("x",encoding="utf-8") as f:
            json.dump({"records":recs, **outcomes(recs)},f,allow_nan=False,indent=2)
            f.write("\n")
    else:
        data=json.loads(args.ledger.read_bytes())
        require(not args.archives or recs == data["records"], "Archived outputs differ from the ledger")
        check_recomputed(outcomes(data["records"]),{k:v for k,v in data.items() if k!="records"})
        print(f"Checked {len(data['records'])} input-bound hosted receipts.")


if __name__ == "__main__":
    main()
