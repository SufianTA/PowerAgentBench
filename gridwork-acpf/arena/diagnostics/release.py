"""Build an explorer snapshot and explain differences from a previously reviewed release."""
import argparse
import json
from pathlib import Path

LIMIT = 1e-4


def snapshot(report, run_url):
    records = []
    sources = {}
    for name, case in report["cases"].items():
        sources[name] = case["source"]["sha256"]
        for entry in case["runs"]:
            fields = entry.get("comparison", {}).get("fields", {})
            offenders = {k:v for k,v in fields.items() if v["count"]}
            records.append({
                "case":name, "profile":entry["profile"], "solver":entry["solver"],
                "result":entry["result"], "url":entry["url"],
                "unit_p":entry.get("unit_p_differences"), "unit_q":entry.get("unit_q_differences"),
                "field_counts":{k:v["count"] for k,v in offenders.items()},
                "peaks":{k:{"max":v["max"],"example":v["examples"][0]["id"]} for k,v in offenders.items()},
                "summary_sha256":entry["file_hashes"]["summary.json"] if entry.get("file_hashes") else None,
                "file_hashes":entry.get("file_hashes",{}),
            })
    return {"reference":report["reference"], "run_url":run_url,"threshold":LIMIT,
            "source_sha256":sources,"records":records}


def diff(old, new):
    def index(payload):
        rows = payload["records"]
        indexed = {(r["case"],r["profile"],r["solver"]):r for r in rows}
        if len(rows) != len(indexed):
            raise ValueError("Duplicate case, profile, solver key")
        return indexed
    a,b = index(old),index(new)
    if old["threshold"] != new["threshold"]:
        raise ValueError("Tolerance changed; regrade the baseline first")
    changes=[]
    for key in sorted(a.keys() | b.keys()):
        left,right = a.get(key),b.get(key)
        case,profile,solver=key
        prior_hash=old.get("source_sha256",{}).get(case)
        current_hash=new.get("source_sha256",{}).get(case)
        if left is None: kind="added"
        elif right is None: kind="removed"
        elif prior_hash is None or current_hash is None: kind="source_identity_unknown"
        elif prior_hash != current_hash: kind="case_changed"
        elif left["result"] != right["result"]: kind="comparison_changed"
        elif any(left.get(k) != right.get(k) for k in ("field_counts","peaks","unit_p","unit_q")):
            kind="diagnostics_changed"
        elif left.get("file_hashes") and right.get("file_hashes") and left["file_hashes"] != right["file_hashes"]:
            kind="bundle_changed"
        elif left.get("summary_sha256") != right.get("summary_sha256"): kind="summary_changed"
        else: continue
        changes.append(dict(case=case,profile=profile,solver=solver,change=kind,
                            before=left and left["result"],after=right and right["result"]))
    return changes


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path)
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--run-url",required=True)
    args=p.parse_args()
    baseline=json.loads(args.baseline.read_bytes())
    fresh=snapshot(json.loads(args.report.read_bytes()),args.run_url)
    changes=diff(baseline,fresh)
    Path("refreshed-evidence.json").write_text(json.dumps(fresh,indent=2,allow_nan=False))
    Path("release-diff.json").write_text(json.dumps(changes,indent=2))
    print(f"Compared {len(fresh['records'])} runs; {len(changes)} changes relative to the pinned baseline.")
