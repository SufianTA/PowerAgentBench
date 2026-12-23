"""Compare a fresh paired run with the prospectively collected raw records."""
import argparse
import json
from math import isclose
from pathlib import Path
from score import key, score


def verify(reference, fresh):
    if reference["partition"] != fresh["partition"] or reference["matpower_commit"] != fresh["matpower_commit"]:
        raise ValueError("Different partition or MATPOWER version")
    if reference["sources"] != fresh["sources"]:
        raise ValueError("Source input or control contract changed")
    baseline = {key(r): r for r in reference["rows"]}
    observed = {key(r): r for r in fresh["rows"]}
    if baseline.keys() != observed.keys():
        raise ValueError("Changed scenario set")
    for k, a in baseline.items():
        b = observed[k]
        for field in ("status", "primary_label","case_sha256"):
            if a.get(field) != b.get(field):
                raise ValueError(f"{k}: changed {field}")
        for field in ("status", "n_initial", "predicted_buses"):
            if (a["forecast"] or {}).get(field) != (b["forecast"] or {}).get(field):
                raise ValueError(f"{k}: changed forecast {field}")
        for field in ("freeze", "release"):
            one, two = a[field] or {}, b[field] or {}
            for item in ("status","final_mask"):
                if one.get(item) != two.get(item):
                    raise ValueError(f"{k}: changed {field} {item}")
        if a["difference"] is not None:
            for field in ("max_vm_pu", "max_angle_rad", "max_terminal_pq_pu"):
                if not isclose(a["difference"][field], b["difference"][field], rel_tol=1e-6, abs_tol=1e-8):
                    raise ValueError(f"{k}: changed numerical {field}")
    x, y = score(reference), score(fresh)
    for field in ("attempted","paired","statuses","presolve","gate","matched_budget","misses","native"):
        if x[field] != y[field]:
            raise ValueError(f"Changed {field}")
    print("Recorded inputs, outcomes, predictions, mask assignments and numerical differences reproduced:",
          fresh["partition"],len(observed),"rows.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("reference", type=Path)
    ap.add_argument("fresh", type=Path)
    args = ap.parse_args()
    verify(json.loads(args.reference.read_bytes()),json.loads(args.fresh.read_bytes()))
