"""Exploratory PV-to-PQ sensitivity for the two refused original test templates.

This post-primary analysis only changes original PV buses with no online generator
to PQ. Its output is deliberately separate from the locked primary study.
"""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess

from experiment import LOADS, WIDTHS, MATPOWER_COMMIT, canonical, describe, digest, one
from risk import screen


CASES = ("case_ACTIVSg200","case1888rte")


def convert_missing_regulators(source):
    case = deepcopy(source)
    online = {int(g[0]) for g in case["gen"] if g[7] > 0}
    changed = []
    for b in case["bus"]:
        if b[1] == 2 and int(b[0]) not in online:
            changed.append(int(b[0]))
            b[1] = 1
    return case, changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-dir", type=Path, required=True)
    parser.add_argument("--matpower", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    revision = subprocess.check_output(["git","-C",str(args.matpower),"rev-parse","HEAD"],text=True).strip()
    if revision != MATPOWER_COMMIT:
        raise ValueError("Unexpected MATPOWER revision")
    locked = json.loads((Path(__file__).parent/"results"/"holdout.json").read_bytes())
    sources = {}
    rows = []
    for name in CASES:
        raw = (args.case_dir/(name+".json")).read_bytes()
        prior = locked["sources"][name]
        file_hash = digest((args.matpower/"data"/(name+".m")).read_bytes())
        if file_hash != prior["source_sha256"] or digest(raw) != prior["evaluated_json_sha256"]:
            raise ValueError("Evaluation input differs from the original experiment: " + name)
        source = json.loads(raw)
        case, changed = convert_missing_regulators(source)
        transformed = describe(case)[1]
        if (changed != prior["pv_without_online_generator"] or transformed["pv_without_online_generator"]
                or prior["pq_with_online_generator"] != transformed["pq_with_online_generator"]):
            raise ValueError("Unexpected source-control normalization")
        restore = deepcopy(case)
        for b in restore["bus"]:
            if int(b[0]) in changed:
                b[1] = 2
        if restore != source:
            raise ValueError("Transformation modified more than the recorded bus types")
        sources[name] = {"source_sha256":file_hash,"evaluated_json_sha256":digest(raw),
                         "before_canonical_sha256":digest(canonical(source)),
                         "after_canonical_sha256":digest(canonical(case)),
                         "changed_pv_to_pq":changed,"statistics_before":prior,"statistics_after":transformed}
        for load in LOADS:
            for width in WIDTHS:
                row = one(case,name,load,width,screen)
                rows.append(row)
                print(name,load,width,row["status"],row["primary_label"],flush=True)
    result={"partition":"exploratory_normalization","git_commit":os.getenv("GITHUB_SHA"),
            "matpower_commit":revision,"locked_primary_commit":locked["git_commit"],
            "policy":"original PV with no online generator becomes PQ; all other source fields retained",
            "sources":sources,"rows":rows}
    args.out.write_text(json.dumps(result,indent=1,allow_nan=False))


if __name__ == "__main__":
    main()
