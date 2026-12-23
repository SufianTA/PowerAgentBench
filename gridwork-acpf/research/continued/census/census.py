"""Census original generator records, cross-checked against native Octave case evaluation."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha1, sha256
import json
import math
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
CATEGORIES = ("no_rows", "all_offline", "one_online_only", "several_all_online",
              "mixed_online_first", "mixed_offline_first")
REGULATED = {2: "pv", 3: "ref"}


def literal_rows(source, name, columns):
    pattern = rf"(?m)^\s*mpc\.{name}\s*=\s*\[([^]]*)\]\s*;"
    matches = list(re.finditer(pattern, source))
    if len(matches) != 1:
        raise ValueError(f"Expected one literal {name} matrix")
    # A later computed assignment would invalidate a literal-only reading.
    outside = source[:matches[0].start()] + source[matches[0].end():]
    if re.search(rf"(?m)^\s*mpc\.{name}\s*(?:\([^)]*\))?\s*=", outside):
        raise ValueError(f"Computed {name} assignment")
    for line in matches[0].group(1).strip().splitlines():
        for row in line.split(";"):
            if row.strip():
                fields = row.replace(",", " ").split()
                values = [float(fields[col]) for col in columns]
                if not all(math.isfinite(x) for x in values):
                    raise ValueError("Nonfinite required source field")
                yield values


def index(value):
    if not value.is_integer():
        raise ValueError(f"Noninteger label or bus type {value}")
    return int(value)


def classify(n, online, first, first_on):
    if n == 0:
        return "no_rows"
    if online == 0:
        return "all_offline"
    if online == n:
        return "one_online_only" if n == 1 else "several_all_online"
    if first == first_on:
        return "mixed_online_first"
    return "mixed_offline_first"


def static_case(raw):
    text = re.sub(r"%[^\n]*", "", raw.decode("utf-8-sig"))
    buses = {}
    for bus, kind in literal_rows(text, "bus", (0, 1)):
        bus, kind = index(bus), index(kind)
        if bus in buses or kind not in (1, 2, 3, 4):
            raise ValueError("Repeated bus label or invalid bus type")
        buses[bus] = kind
    if not buses:
        raise ValueError("Empty source bus set")
    generators = defaultdict(list)
    for row, (bus, status) in enumerate(literal_rows(text, "gen", (0, 7)), start=1):
        bus = index(bus)
        if bus not in buses:
            raise ValueError(f"Generator {row} refers to absent bus {bus}")
        generators[bus].append((row, status > 0))
    endpoints = []
    for f, t in literal_rows(text, "branch", (0, 1)):
        f, t = index(f), index(t)
        if f not in buses or t not in buses:
            raise ValueError("Branch endpoint absent")
        endpoints.append((min(f, t), max(f, t)))
    wiring = [sorted(buses), sorted(endpoints)]
    wiring_id = sha256(json.dumps(wiring, separators=(",", ":")).encode()).hexdigest()
    regulated = []
    for bus, kind in sorted(buses.items()):
        if kind in REGULATED:
            group = generators[bus]
            first = group[0][0] if group else 0
            online = [i for i, running in group if running]
            regulated.append((bus, kind, len(group), len(online), first, online[0] if online else 0))
    return len(buses), len(endpoints), wiring_id, regulated


def assess_case(item, root, native):
    path = root / item["path"]
    raw = path.read_bytes()
    blob = sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    if len(raw) != item["size"] or blob != item["sha"]:
        raise ValueError("Input differs from frozen Git blob")
    nbus, nbranch, wiring, regulated = static_case(raw)
    error_file = native / (path.stem + ".error")
    if error_file.exists():
        raise ValueError("Octave: " + error_file.read_text().strip())
    table = native / (path.stem + ".tsv")
    observed = sorted(tuple(map(int, line.split())) for line in table.read_text().splitlines() if line.strip())
    if observed != regulated:
        raise ValueError("Native source evaluation disagrees on regulated rows")
    counts = {k: dict.fromkeys(CATEGORIES, 0) for k in REGULATED.values()}
    exposed = []
    for bus, kind, n, online, first, first_on in regulated:
        label = classify(n, online, first, first_on)
        counts[REGULATED[kind]][label] += 1
        if label == "mixed_offline_first":
            exposed.append([bus, kind, first, first_on, n, online])
    return {"source_sha256": sha256(raw).hexdigest(), "buses": nbus, "branches": nbranch,
            "topology_sha256": wiring, "native_verified_regulated_buses": len(regulated),
            "counts": counts, "exposed_buses": exposed, "positive": bool(exposed)}


def census(root, native):
    roster = json.loads((HERE / "roster.json").read_bytes())
    expected = sorted(row["path"] for row in roster["sources"])
    if expected != sorted(p.name for p in root.glob("*.m") if p.is_file()):
        raise ValueError("Source tree and registered root roster differ")
    cases = []
    for item in roster["sources"]:
        name = item["path"]
        match = re.fullmatch(r"pglib_opf_case[0-9]+[a-z]*_(.+)\.m", name)
        row = {"path": name, "git_blob": item["sha"], "family": match.group(1) if match else "unclassified"}
        try:
            row.update(assess_case(item, root, native), outcome="assessed")
        except (ValueError, KeyError, IndexError, OSError) as exc:
            row.update(outcome="unassessed", reason=str(exc))
        cases.append(row)
    return {"protocol_commit": "d7d770626166a02f3286783505aa69d8126fbf07",
            "source_commit": roster["commit"], "exposed_bus_columns": [
                "source_bus", "source_type", "first_row_1based", "first_online_row_1based",
                "generator_rows", "online_rows"], "cases": cases}


def summary(cases):
    measured = [r for r in cases if r["outcome"] == "assessed"]
    families = defaultdict(list)
    wiring = defaultdict(list)
    for row in cases:
        families[row["family"]].append(row)
    for row in measured:
        wiring[row["topology_sha256"]].append(row)
    groups = lambda xs: {"total": len(xs), "assessed": sum(r["outcome"] == "assessed" for r in xs),
                          "positive": sum(r.get("positive", False) for r in xs)}
    counts = {k: {c: sum(row["counts"][k][c] for row in measured) for c in CATEGORIES}
              for k in REGULATED.values()}
    return {"sources": groups(cases), "unique_source_contents": len({r["source_sha256"] for r in measured}),
            "unique_assessed_labeled_topologies": len(wiring),
            "positive_labeled_topologies": sum(any(r["positive"] for r in xs) for xs in wiring.values()),
            "repeated_labeled_topologies": {h: [{"path": r["path"], "positive": r["positive"]} for r in xs]
                                            for h, xs in wiring.items() if len(xs) > 1},
            "native_verified_regulated_buses": sum(r["native_verified_regulated_buses"] for r in measured),
            "counts": counts, "families": {f: groups(xs) for f, xs in sorted(families.items())}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pglib", type=Path)
    parser.add_argument("native", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = census(args.pglib, args.native)
    result["summary"] = summary(result["cases"])
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result["summary"], indent=2))
