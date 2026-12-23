"""Create an offline, redistributable two-run export with a known 2.5 MVAr reporting error."""
import argparse
import copy
import csv
import io
from pathlib import Path

from arena_pair import BRIDGE
import example


def members(source=example.SOURCE):
    files=example.bundle(source)
    manifest,report=files["manifest.json"],files["report.json"]
    alt="altered-export"
    manifest["solvers"][alt]=copy.deepcopy(manifest["solvers"]["reference"])
    run=copy.deepcopy(report["runs"][0])
    run.update(solver=alt,run_id="teaching-altered")
    report["runs"].append(run)
    for key,value in list(files.items()):
        if key.startswith("reference/"):
            files[alt+"/"+key.split("/",1)[1]]=copy.deepcopy(value)
    files[alt+"/summary.json"]["run_id"]=run["run_id"]
    reader=list(csv.DictReader(io.StringIO(files[alt+"/branch.csv"])))
    row=next(r for r in reader if r["branch"]=="42-7-2")
    row["q_to_mvar"]=float(row["q_to_mvar"])+2.5
    files[alt+"/branch.csv"]=example.csv_data([list(reader[0]),*[list(r.values()) for r in reversed(reader)]])
    return files


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    args=p.parse_args()
    args.directory.mkdir()
    (args.directory/"teaching.m").write_bytes(example.SOURCE)
    example.write(args.directory/"results.zip",members())
