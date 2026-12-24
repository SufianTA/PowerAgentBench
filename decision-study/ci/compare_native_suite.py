"""Compare all test identities and outcomes across the stock and patched split CI jobs."""
import argparse
from collections import Counter
import json
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile


def collect(archives):
    tests = {}
    for archive in archives:
        with ZipFile(archive) as zipped:
            members = [name for name in zipped.namelist() if name.endswith(".xml")]
            if len(members) != 1:
                raise ValueError(f"Expected exactly one XML report in {archive.name}")
            root = ElementTree.fromstring(zipped.read(members[0]))
        for case in root.iter("testcase"):
            name = case.attrib.get("classname", "") + "::" + case.attrib["name"]
            if name in tests:
                raise ValueError(f"Repeated test in split suite: {name}")
            status = next((kind for kind in ("error", "failure", "skipped") if case.find(kind) is not None), "passed")
            tests[name] = status
    if not tests:
        raise ValueError("Found no tests in the supplied archives")
    return tests


def compare(stock, patched):
    common = stock.keys() & patched.keys()
    transitions = [{"test": name, "stock": stock[name], "patched": patched[name]}
                   for name in sorted(common) if stock[name] != patched[name]]
    added = sorted(patched.keys() - stock.keys())
    removed = sorted(stock.keys() - patched.keys())
    losses = [row for row in transitions if row["stock"] == "passed" or row["patched"] in {"failure", "error"}]
    return {
        "counts": {"stock": dict(Counter(stock.values())), "patched": dict(Counter(patched.values()))},
        "common_tests": len(common),
        "outcome_changes": transitions,
        "removed_tests": removed,
        "new_tests": [{"test": name, "outcome": patched[name]} for name in added],
        "unchanged_failures": sorted(n for n in common if stock[n] == patched[n] and stock[n] in {"failure", "error"}),
        "no_observed_regression": not (removed or losses or any(patched[n] != "passed" for n in added)),
        "all_patched_tests_passed_or_skipped": all(x in {"passed", "skipped"} for x in patched.values()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, nargs="+", required=True)
    parser.add_argument("--patched", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = compare(collect(args.stock), collect(args.patched))
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k in {"counts", "common_tests", "no_observed_regression"}}))
    raise SystemExit(0 if report["no_observed_regression"] else 1)
