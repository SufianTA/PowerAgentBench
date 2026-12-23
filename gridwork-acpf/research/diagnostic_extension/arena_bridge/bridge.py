"""Review one offline PowerArena custom-case ZIP against the exact submitted .m bytes."""
import argparse
from collections import defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from adapter_review.review import VERSION, physics_method
from arena.identity import branch_ids, generator_ids
from research.adapter_revision_trial.hosted_rts.compare_hosted_rts import parse_number, pqp
from literal import Unsupported, parse_source

PROFILES = {"pf-basic-v1": "basic", "pf-qlim-v1": "qlim"}
UNITS = {"vm_pu":"per unit", "va_deg":"degrees", "p_mw":"MW", "q_mvar":"Mvar",
         "p_from_mw":"MW", "q_from_mvar":"Mvar", "p_to_mw":"MW", "q_to_mvar":"Mvar"}
COLS = {"bus": ["bus","vm_pu","va_deg"], "gen": ["gen","p_mw","q_mvar"],
        "branch": ["branch","p_from_mw","q_from_mvar","p_to_mw","q_to_mvar"]}
FORMAT_ERRORS = (Unsupported, UnicodeError, KeyError, TypeError, ValueError, OverflowError,
                 IndexError, AttributeError, RuntimeError, BadZipFile, csv.Error)


def require(condition, message):
    if not condition:
        raise Unsupported(message)


def read_member(z, path):
    require(z.getinfo(path).file_size <= 32 * 1024 * 1024, "Archive member exceeds 32 MiB")
    return z.read(path).decode("utf-8-sig")


def unique_keys(pairs):
    d = {}
    for k, v in pairs:
        require(k not in d, "Repeated JSON metadata key")
        d[k] = v
    return d


def json_member(z, path):
    obj = json.loads(read_member(z, path), object_pairs_hook=unique_keys)
    require(isinstance(obj, dict), "Expected a JSON metadata object")
    return obj


def table(z, solver, name):
    reader = csv.DictReader(io.StringIO(read_member(z, f"{solver}/{name}.csv"), newline=""))
    cols = reader.fieldnames or []
    require(len(cols) == len(set(cols)) and set(cols) == set(COLS[name]), "Unexpected or duplicate " + name + " CSV columns")
    records = {}
    for row in reader:
        require(None not in row and None not in row.values() and row[name] not in records,
                "Incomplete, extra or duplicate CSV record in " + name)
        records[row[name]] = row
    return records


def pair(value):
    return [value.real, value.imag]


def source_state(z, solver, case):
    buses = table(z, solver, "bus")
    gens = table(z, solver, "gen")
    lines = table(z, solver, "branch")
    labels = [int(row[0]) for row in case["bus"]]
    require(set(buses) == {str(i) for i in labels}, "Bus identifiers do not match the original source")
    lookup = generator_ids(case)
    online = {label for i, label in lookup.items() if case["gen"][i][7] > 0}
    require(set(gens) == online or set(gens) == set(lookup.values()), "Generator UIDs do not match PowerIO source identities")
    sums = defaultdict(complex)
    for i, uid in lookup.items():
        if uid not in gens:
            continue
        value = pqp(gens[uid], "p_mw", "q_mvar")
        require(uid in online or value == 0, "An offline generator has nonzero reported generation")
        sums[int(case["gen"][i][0])] += value
    line_ids = branch_ids("", case["branch"])
    require(set(lines) == set(line_ids.values()), "Branch UIDs do not match all original oriented source rows")
    ordered = [lines[line_ids[i]] for i in range(len(line_ids))]
    return {"converged": True, "bus_ids": labels,
            "vm_pu":[parse_number(buses[str(i)]["vm_pu"]) for i in labels],
            "va_deg":[parse_number(buses[str(i)]["va_deg"]) for i in labels],
            "generation_by_bus_mva":[pair(sums[n]) for n in labels],
            "branch_from_mva":[pair(pqp(r,"p_from_mw","q_from_mvar")) for r in ordered],
            "branch_to_mva":[pair(pqp(r,"p_to_mw","q_to_mvar")) for r in ordered]}


def bind(report, manifest, raw):
    require(report.get("arena_results") == 1, "Unsupported PowerArena report version")
    upload = report["upload"]
    require(upload["format"] == "matpower", "Expected a MATPOWER upload")
    checksum = hashlib.sha256(raw).hexdigest()
    require(upload.get("sha256") == checksum and upload.get("bytes") == len(raw),
            "Original source bytes do not match the archive upload receipt")
    cases = report["cases"]
    require(isinstance(cases,list) and len(cases) == 1, "Exactly one archived case is required")
    desc = cases[0]
    require(desc.get("source_sha256") == checksum, "Archived case digest differs from the uploaded source")
    require(manifest["case"] == upload["filename"] == desc["title"], "Archive case labels disagree")
    require(report.get("provenance",{}).get("powerio") == "0.12.5",
            "Source UID mapping requires the archived PowerIO 0.12.5 provenance")
    require(desc.get("bus_kinds_restated") == {"pq_to_pv":0, "pv_to_pq":0}, "Restated bus controls are outside original-source scope")
    profile = manifest["profile"]
    require(profile in PROFILES and len(report["profiles"]) == 1 and
            report["profiles"][0].get("name") == profile and report["profiles"][0].get("analysis") == "acpf",
            "Only a single consistent AC basic or Q-limit profile is supported")
    require(all(manifest["units"].get(k) == v for k,v in UNITS.items()), "Physical units do not match the CSV contract")
    case = parse_source(raw)
    require(all(desc["counts"].get(k) == len(case[k]) for k in COLS), "Source and archived case counts disagree")
    require(isinstance(report["runs"],list), "Report run roster is missing")
    names = [r.get("solver") for r in report["runs"]]
    require(len(names) == len(set(names)) and set(names) == set(manifest["solvers"]),
            "Run roster disagrees with the manifest solver roster")
    return case, desc, profile


def declared(meta):
    return {key: meta.get(key) for key in ("result","status","termination")}


def inspect_solver(z, name, meta, run, case, desc, profile, tolerance):
    require(isinstance(name,str) and re.fullmatch(r"[A-Za-z0-9_-]+",name), "Unsupported solver label")
    require(run.get("case") == desc["key"] and run.get("profile") == profile and run.get("analysis") == "acpf",
            "Solver run is associated with another case, profile or analysis")
    require(meta.get("status") == run.get("status") and meta.get("termination") == run.get("termination"),
            "Run report and manifest disagree on the original solver status")
    require(meta.get("result") is True and meta.get("termination") == "converged", "No original converged solver output to audit")
    required = {"summary.json", "verification.json", "bus.csv", "gen.csv", "branch.csv"}
    require(required <= set(meta.get("files", [])), "Manifest lacks a required solver result file")
    summary = json_member(z, name + "/summary.json")
    verify = json_member(z, name + "/verification.json")
    require(declared(verify) == declared(meta), "Verification and manifest disagree on the original solver status")
    require(summary.get("contract") == 1 and summary.get("analysis") == "acpf" and
            summary.get("termination") == meta["termination"] and
            bool(run.get("run_id")) and summary.get("run_id") == run["run_id"],
            "Solver summary is unbound or belongs to another analysis or run")
    state = source_state(z, name, case)
    return physics_method({"case":case,"profile":PROFILES[profile],"solution":state}, tolerance, True)


def problem(exc):
    # Format errors from standard-library parsers can contain file data or run IDs.
    return str(exc) if isinstance(exc, Unsupported) else "Missing, unreadable, or malformed source or archive member"


def abstain(reason):
    return {"decision":"indeterminate","reason":reason,"witness":None}


def measure(archive, source, tolerance=1e-6):
    require(0 < tolerance <= 1e-3, "Tolerance must be positive and at most 1e-3")
    result = {"schema":"powerarena-source-bridge/v1","reviewer_version":VERSION,
              "source_sha256":None,"archive_sha256":None,"profile":None,"tolerance":tolerance,
              "source_model":"original MATPOWER v2, zero restatements","binding":"unconfirmed",
              "bridge_status":"indeterminate","reason":None,"solvers":{}}
    try:
        raw = Path(source).read_bytes()
        result["source_sha256"] = hashlib.sha256(raw).hexdigest()
        with Path(archive).open("rb") as f:
            h = hashlib.sha256()
            while chunk := f.read(1024 * 1024):
                h.update(chunk)
            result["archive_sha256"] = h.hexdigest()
            f.seek(0)
            with ZipFile(f) as z:
                names = z.namelist()
                require(len(names) == len(set(names)), "Ambiguous duplicate ZIP member")
                manifest = json_member(z, "manifest.json")
                result["profile"] = manifest.get("profile")
                for name, meta in manifest["solvers"].items():
                    require(isinstance(meta,dict) and isinstance(name,str) and re.fullmatch(r"[A-Za-z0-9_-]+", name),
                            "Invalid solver manifest entry")
                    result["solvers"][name] = {"hosted_manifest": declared(meta), "source_review":None}
                report = json_member(z,"report.json")
                case, desc, profile = bind(report, manifest, raw)
                result.update(binding="upload_sha256_and_case_sha256_matched", bridge_status="reviewed",
                              source_counts={k:len(case[k]) for k in COLS}, powerio="0.12.5")
                for run in report["runs"]:
                    name = run["solver"]
                    try:
                        output = inspect_solver(z,name,manifest["solvers"][name],run,case,desc,profile,tolerance)
                    except FORMAT_ERRORS as exc:
                        output = abstain(problem(exc))
                    result["solvers"][name]["source_review"] = output
    except (OSError,) + FORMAT_ERRORS as exc:
        result.update(bridge_status="indeterminate", reason=problem(exc))
        for entry in result["solvers"].values():
            entry["source_review"] = abstain(result["reason"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("source",type=Path)
    parser.add_argument("--output", type=Path, help="write the receipt to a new file (default: stdout)")
    parser.add_argument("--tolerance",type=float,default=1e-6)
    args = parser.parse_args()
    receipt = measure(args.archive,args.source,args.tolerance)
    text = json.dumps(receipt,indent=2,sort_keys=True,allow_nan=False) + "\n"
    if args.output:
        try:
            with args.output.open("x", encoding="utf-8") as f:
                f.write(text)
        except FileExistsError:
            print(f"--output {args.output}: already exists. Choose a new filename.", file=sys.stderr)
            return 1
        except OSError as exc:
            print(f"--output {args.output}: cannot write receipt ({exc.strerror}).", file=sys.stderr)
            return 1
    else:
        print(text,end="")
    verdicts = {s["source_review"]["decision"] for s in receipt["solvers"].values()}
    if receipt["bridge_status"] != "reviewed" or not verdicts or "indeterminate" in verdicts:
        return 3
    return 2 if "inconsistent" in verdicts else 0


if __name__ == "__main__":
    sys.exit(main())
