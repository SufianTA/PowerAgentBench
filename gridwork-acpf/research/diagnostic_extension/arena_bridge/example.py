"""Write a redistributable tiny PowerArena-style archive and exact original source."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

SOURCE = b"""function mpc = teaching_case
mpc.version = '2';
mpc.baseMVA = 100;
mpc.bus = [
42 3 0 0 0 0 1 1 0 110 1 1.05 .95;
7 1 0 6 0 0 1 1 0 110 1 1.05 .95;
];
mpc.gen = [
42 0 -2 40 -40 1 100 1 50 -50;
42 0 -4 40 -40 1 100 1 50 -50;
7 0 0 40 -40 1 100 0 50 -50;
];
mpc.branch = [
42 7 0 .2 .02 50 50 50 0 0 1 -360 360;
42 7 0 .31 .04 50 50 50 0 0 1 -360 360;
7 42 0 .28 .06 50 50 50 0 0 1 -360 360;
];
"""
UNITS = {"vm_pu":"per unit","va_deg":"degrees","p_mw":"MW","q_mvar":"Mvar",
         "p_from_mw":"MW","p_to_mw":"MW","q_from_mvar":"Mvar","q_to_mvar":"Mvar"}


def csv_data(rows):
    out = io.StringIO(newline="")
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


def bundle(source=SOURCE, profile="pf-basic-v1"):
    digest = hashlib.sha256(source).hexdigest()
    name = "reference"
    case_name, run_id = "teaching", "teaching-reference-" + profile
    files = ["bus.csv","gen.csv","branch.csv","summary.json","verification.json"]
    outcome = {"result":True,"status":"verified","termination":"converged"}
    manifest = {"case":"teaching.m","profile":profile,"units":dict(UNITS),
                "solvers":{name:{**outcome,"files":files}}}
    report = {"arena_results":1,"upload":{"format":"matpower","sha256":digest,
              "bytes":len(source),"filename":"teaching.m"},"provenance":{"powerio":"0.12.5"},
              "cases":[{"title":"teaching.m","key":case_name,"source_sha256":digest,
                        "counts":{"bus":2,"gen":3,"branch":3},
                        "bus_kinds_restated":{"pv_to_pq":0,"pq_to_pv":0}}],
              "profiles":[{"name":profile,"analysis":"acpf"}],
              "runs":[{"solver":name,"case":case_name,"profile":profile,"analysis":"acpf",
                       "run_id":run_id,"termination":"converged","status":"verified"}]}
    return {"manifest.json":manifest, "report.json":report,
            name + "/summary.json":{"analysis":"acpf","contract":1,"run_id":run_id,"termination":"converged"},
            name + "/verification.json":dict(outcome),
            name + "/bus.csv":csv_data([["bus","vm_pu","va_deg"],["7",1,0],["42",1,0]]),
            name + "/gen.csv":csv_data([["gen","p_mw","q_mvar"],["bus-42-2",0,-4],["bus-42",0,-2]]),
            name + "/branch.csv":csv_data([
                ["branch","p_from_mw","q_from_mvar","p_to_mw","q_to_mvar"],
                ["7-42",0,-3,0,-3],["42-7-2",0,-2,0,-2],["42-7",0,-1,0,-1]])}


def write(path, members):
    with ZipFile(path,"x",compression=ZIP_DEFLATED) as z:
        for k,v in members.items():
            z.writestr(k,json.dumps(v,allow_nan=False) if isinstance(v,dict) else v)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_directory", type=Path)
    args = p.parse_args()
    args.new_directory.mkdir()
    (args.new_directory/"teaching.m").write_bytes(SOURCE)
    write(args.new_directory/"results.zip",bundle())


if __name__ == "__main__":
    main()
