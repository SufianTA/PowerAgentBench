"""Measure incremental coverage and native basic PF for every eligible model."""
import base64
from collections import Counter
import gzip
import json
from pathlib import Path
import sys

from study import census
from bus_names_v1 import parse_bus_names


def run(mp, baseline):
    candidate = census(mp, parse_bus_names, solve_all=True)
    before = {row["name"]: row for row in baseline["records"]}
    added, solves = [], []
    for row in candidate["records"]:
        old = before.pop(row["name"])
        assert row["sha256"] == old["sha256"]
        if old["reader"] == "parsed":
            for key in ("reader", "source_gate", "size", "native_comparison"):
                assert row[key] == old[key], (row["name"], key)
        elif row["reader"] == "parsed":
            added.append(row)
        if "native_pf_basic" in row:
            solves.append({"name": row["name"], "reader": "released" if old["reader"] == "parsed" else "candidate_only",
                           "buses": row["size"]["bus"], **row["native_pf_basic"]})
    assert not before
    return {"schema": "terminal-literal-bus-names/v1", "matpower_commit": candidate["matpower_commit"],
            "data_tree": candidate["data_tree"], "octave": candidate["octave"],
            "models": candidate["model_count"], "reader": candidate["model_reader"],
            "source_gate": candidate["model_source_gate"], "previously_parsed_preserved": baseline["model_reader"]["parsed"],
            "release_first_field_of_new_parses": dict(Counter(next(r for r in baseline["records"] if r["name"] == a["name"])["first_field"] for a in added)),
            "new_parses": added, "native_basic_all_eligible": solves}


if __name__ == "__main__":
    mp, original, output = map(Path, sys.argv[1:])
    result = run(mp.resolve(), json.loads(original.read_text()))
    raw = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    output.write_bytes(raw)
    print("CATALOG_EXPLORATORY_GZIP=" + base64.b64encode(gzip.compress(raw, mtime=0)).decode())
