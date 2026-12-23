"""Verify matched offline PowerIO and direct PPC runs against native MATPOWER."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "aggregate"))
from verify import read_report


if __name__ == "__main__":
    observed = json.loads((HERE / "native.json").read_bytes())
    reference = json.loads((HERE.parent / "reference/native.json").read_bytes())
    report = read_report(observed, reference, ("direct","powerio"))
    for arm in ("direct","powerio"):
        for mode in (False,True):
            rows = [r for r in report["outcomes"] if r["arm"]==arm and r["limits"]==mode]
            measured = [r for r in rows if r["status"] != "unassessed"]
            print(arm, "limits" if mode else "basic", "measured", len(measured), "/", len(rows),
                  "network passes", sum(r["network_pass"] for r in measured),
                  "unit passes", sum(r["unit_pass"] for r in measured))
