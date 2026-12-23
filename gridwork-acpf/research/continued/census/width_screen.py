"""Describe PV buses with co-located online machines and heterogeneous reactive ranges."""
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

from census import HERE, index, literal_rows


def screen(path):
    text = re.sub(r"%[^\n]*", "", path.read_text(encoding="utf-8-sig"))
    pv = {index(b) for b, k in literal_rows(text, "bus", (0, 1)) if k == 2}
    machines = defaultdict(list)
    for b, hi, lo, target, status in literal_rows(text, "gen", (0, 3, 4, 5, 7)):
        if status > 0 and index(b) in pv:
            machines[index(b)].append((target, hi-lo))
    strict, pair = [], []
    for bus, group in sorted(machines.items()):
        positive = [(target, width) for target, width in group if width > 1e-9]
        match = any(abs(v-w) <= 1e-9 and abs(a-b) > 1e-9
                    for i,(v,a) in enumerate(positive) for w,b in positive[i+1:])
        if match:
            pair.append(bus)
            targets = [v for v,_ in group]
            if max(targets) - min(targets) <= 1e-9:
                strict.append(bus)
    return {"all_online_targets_agree": strict, "at_least_one_common_target_pair": pair}


if __name__ == "__main__":
    rows = {}
    for item in json.loads((HERE / "roster.json").read_text())["sources"]:
        try:
            rows[item["path"]] = screen(Path(sys.argv[1]) / item["path"])
        except (ValueError, OSError, IndexError) as exc:
            rows[item["path"]] = {"unassessed": str(exc)}
    Path(sys.argv[2]).write_text(json.dumps(rows, indent=2) + "\n")
    for key in ("all_online_targets_agree", "at_least_one_common_target_pair"):
        matches = {n: vals[key] for n, vals in rows.items() if vals.get(key)}
        print("WIDTH_SCREEN", key, len(matches), sum(map(len, matches.values())),
              json.dumps({n: [len(v), v[0]] for n,v in matches.items()}))
    print("WIDTH_UNASSESSED", sum("unassessed" in r for r in rows.values()))
