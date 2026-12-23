"""Render the fixed census from numerical receipts and verify group accounting."""
from collections import Counter
import json
from pathlib import Path

from census import CATEGORIES, HERE, REGULATED, summary

doc = json.loads((HERE / "census.json").read_bytes())
cases = doc["cases"]
s = summary(cases)
assert s == doc["summary"]
assert len(cases) == len({r["path"] for r in cases}) == 66
for row in cases:
    if row["outcome"] == "assessed":
        assert sum(sum(d.values()) for d in row["counts"].values()) == row["native_verified_regulated_buses"]
        for i, name in REGULATED.items():
            assert sum(v[1] == i for v in row["exposed_buses"]) == row["counts"][name]["mixed_offline_first"]
        assert all(v[2] < v[3] and 0 < v[5] < v[4] for v in row["exposed_buses"])
        assert row["positive"] == bool(row["exposed_buses"])
print("Verified all per-bus, per-source, family and topology accounting.")
out = ["# How often does an original PGLib file put an offline generator first?", "",
       "This study counted a specific input condition in all 66 typical-operations cases at the root of PGLib-OPF v23.07. At a regulated bus, an offline first generator and a later available generator can cause a first-row-only importer to assign the control role to the unavailable machine. No generator records were inserted, reordered or modified.", "",
       f"**{s['sources']['positive']} of {s['sources']['assessed']} evaluated sources** contained at least one such bus. The census tracked {s['native_verified_regulated_buses']:,} regulated buses, including {s['counts']['pv']['mixed_offline_first']:,} exposed PV buses and {s['counts']['ref']['mixed_offline_first']:,} exposed reference buses. Byte identities, raw source-row numbers and non-exposed counts are preserved in the ledger.", "",
       "## Availability groups", "",
       "| Native category | PV buses | Reference buses |", "|---|---:|---:|"]
labels = ("No generator rows","All generators offline","One online unit, no offline units",
          "Multiple units, all online","Mixed, online row first","Mixed, offline row first")
for c,label in zip(CATEGORIES,labels):
    out.append(f"| {label} | {s['counts']['pv'][c]:,} | {s['counts']['ref'][c]:,} |")
out.extend(["", "## Source and family denominators", "",
            "| Filename family | Selected | Assessed | Naturally exposed |", "|---|---:|---:|---:|"])
for family, metrics in s["families"].items():
    out.append(f"| {family} | {metrics['total']} | {metrics['assessed']} | {metrics['positive']} |")
out.extend(["",f"The {s['sources']['assessed']} assessed sources had {s['unique_source_contents']} distinct file contents and {s['unique_assessed_labeled_topologies']} distinct labeled branch-multiset topologies. {s['positive_labeled_topologies']} such groups contained an exposed file. The ledger lists every member of a repeated topology group. The wiring fingerprint retains parallel and offline branches while ignoring row order and endpoint direction. Common operating scenarios or source families do not provide independent observations.", "",
            "## All naturally exposed sources", "", "| Source | PV buses | Reference buses |", "|---|---:|---:|"])
for c in sorted([r for r in cases if r.get("positive")],key=lambda r:(r["buses"],r["path"])):
    out.append(f"| {c['path']} | {c['counts']['pv']['mixed_offline_first']} | {c['counts']['ref']['mixed_offline_first']} |")
out.extend(["","## Provenance and limitations","",
            "The roster was frozen before reading these original generator matrices for this census. Prior work had already identified individual affected networks. Every regulated bus's type, count, available count, first source row and first available source row were evaluated independently by a Python reader of the literal file and GNU Octave executing the original case. An initial native run left 23 observations unassessed because Octave's minimum aggregation wrote NaN for an empty group. Replacing only that empty-group sentinel with zero restored the specified row convention. Both runs are linked below.",
            "", "PGLib is a curated optimization benchmark collection. The counts describe source representation in this fixed archive. The ability to converge, numerical discrepancy magnitude, real grid operation and the behavior of another conversion pipeline each require separate measurements. Family grouping here uses filename suffixes. Relabeled or related networks can appear in different topology groups.",
            "", "[Frozen protocol](PROTOCOL.md) · [Roster](roster.json) · [Source-level ledger](census.json) · [Initial cross-check](https://github.com/SufianTA/PowerAgentBench/actions/runs/51448376633) · [Corrected dual-reader run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51449092364)",
            "", "## Reproduce","", "Create an empty native output directory. Set PGLIB_DIR to the absolute path of the pinned PGLib checkout and NATIVE_DIR to that output directory. From this study directory, run the following commands with GNU Octave and Python 3.10 or later.", "",
            "\x60\x60\x60sh", "octave-cli --quiet native_read.m", 'python census.py "$PGLIB_DIR" "$NATIVE_DIR" reproduced.json', "cmp census.json reproduced.json", "python report.py", "\x60\x60\x60",""])
(HERE / 'README.md').write_text('\n'.join(out),encoding='utf-8')
