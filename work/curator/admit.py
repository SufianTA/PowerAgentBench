"""Admit frozen synthetic trios and recheck with the official external-suite CLI."""
import argparse
import collections
import importlib.metadata
import json
import platform
import subprocess
import sys
from pathlib import Path

from freeze import HERE, dump, file_hash

DEFAULT_BENCHMARK = HERE.parents[1] / "benchmarks" / "steady" / "contingency_overload_decision"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verified_manifest(frozen):
    manifest = read(frozen / "manifest.json")
    for root, key in ((frozen, "source_files"), (HERE, "protocol_files")):
        for name, expected in manifest[key].items():
            if file_hash(root / name) != expected:
                raise ValueError(f"Frozen file changed: {name}")
    return manifest


def check_group(group, ev, oracle):
    cases = {role: ev.external_case(group[role]) for role in ev.ROLES}
    ev.validate_redispatch(cases["base"], cases["changed"])
    ch, perm = cases["changed"], cases["permuted"]
    if (sorted(ch["gen"]) != sorted(perm["gen"]) or ch["gen"] == perm["gen"]
            or any(ch[k] != perm[k] for k in ev.FIELDS if k != "gen")):
        raise ValueError("Invalid permutation source")
    ev.qualify_group(cases, oracle.intact, "intact", group["network"])
    observations = ev.qualify_group(cases, oracle.solve, "post-outage", group["network"])
    return {role: result["overload"] for role, result in observations.items()}


def reason(error):
    msg = str(error)
    phase = "intact" if " intact qualification:" in msg else (
        "post-outage" if " post-outage qualification:" in msg else "source")
    if "Operating limit exceeded:" in msg:
        why = msg.partition("Operating limit exceeded: ")[2].partition("=")[0]
    elif "decision margin" in msg:
        why = "monitor_not_clear_by_1_mva" if phase == "intact" else "monitor_within_1_mva"
    elif "disconnects the network" in msg:
        why = "disconnected"
    else:
        why = msg.split("qualification: ")[-1]
    return phase + "/" + why


def summarize(rows):
    labels = collections.Counter(row["status"] for row in rows)
    flips = labels["clear_to_overload"] + labels["overload_to_clear"]
    stable = labels["clear_to_clear"] + labels["overload_to_overload"]
    return {"attempted": len(rows), "admitted": flips + stable, "quarantined": labels["quarantined"],
            "flipping": flips, "stable": stable, "classes": dict(labels),
            "quarantine_first_failure": dict(collections.Counter(
                row["reason"] for row in rows if row["status"] == "quarantined"))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument("--frozen", type=Path, default=HERE / "frozen")
    parser.add_argument("--out-dir", type=Path, default=HERE / "run")
    args = parser.parse_args()
    manifest = verified_manifest(args.frozen)
    sys.path.insert(0, str(args.benchmark.resolve()))
    import evaluate as ev
    import oracle
    root = args.out_dir
    root.mkdir(parents=True, exist_ok=False)
    for d in ("public", "private"):
        (root / d).mkdir()
    assignments = manifest["assignments"]
    summary = {"frozen_manifest_sha256": file_hash(args.frozen / "manifest.json"),
               "environment": {"python": platform.python_version(), **{n: importlib.metadata.version(n)
                               for n in ("numpy", "scipy", "pypower")}},
               "benchmark_sha256": {n: file_hash(args.benchmark / n)
                                    for n in ("evaluate.py", "oracle.py", "run_study.py")}, "arms": {}}
    for arm in ("natural", "stress"):
        ledger, accepted = [], []
        source = read(args.frozen / f"{arm}_candidates.json")
        for i, entry in enumerate(source):
            name = entry["network"]
            row = {"candidate": i, "network": name, "split": assignments[name]}
            try:
                result = check_group(entry, ev, oracle)
            except (ArithmeticError, KeyError, IndexError, TypeError, ValueError, RuntimeError) as e:
                row.update(status="quarantined", reason=reason(e), detail=str(e))
            else:
                pre, post = ["overload" if result[r] else "clear" for r in ("base", "changed")]
                row.update(status=pre + "_to_" + post, accepted_index=len(accepted))
                accepted.append(entry)
            ledger.append(row)
        suite = root / "private" / f"{arm}_accepted.json"
        dump(suite, accepted)
        dump(root / "private" / f"{arm}_screening.json", ledger)
        present = {e["network"] for e in accepted}
        holdout = sorted(n for n in present if assignments[n] == "holdout")
        report = {"all": summarize(ledger),
                  "families": {family: summarize([r for r in ledger if r["network"] == family])
                               for family in assignments}, "splits": {}}
        for split in ("development", "holdout"):
            subset = [r for r in ledger if r["split"] == split]
            stats = summarize(subset)
            if not holdout or not present.difference(holdout):
                stats.update(official_admission="unavailable; requires eligible cases in both splits")
                report["splits"][split] = stats
                continue
            panel = root / "public" / f"{arm}_{split}.json"
            key = root / "private" / f"{arm}_{split}_key.json"
            subprocess.run([sys.executable, str(args.benchmark / "run_study.py"), "prepare",
                "--suite", str(suite), "--holdout", *holdout, "--split", split,
                "--public", str(panel), "--key", str(key)], check=True)
            payload, answer = read(panel), read(key)
            ev.check_panel(payload)
            def outcome(pair):
                return ["overload" if answer["truth"][pair[x]]["overload"] else "clear"
                        for x in ("base", "changed")]
            actual = collections.Counter("_to_".join(outcome(p)) for p in answer["pairs"])
            expected = collections.Counter(r["status"] for r in subset if r["status"] != "quarantined")
            if actual != expected or (len(payload["cases"]), payload["budget"]) != (
                    stats["admitted"] * 3, stats["admitted"]):
                raise ValueError(f"Admission/denominator mismatch for {arm} {split}")
            stats.update(panel_id=payload["panel_id"], public_sha256=file_hash(panel),
                         private_key_sha256=file_hash(key), cases=len(payload["cases"]), budget=payload["budget"])
            report["splits"][split] = stats
        summary["arms"][arm] = report
        dump(root / f"{arm}_summary.json", report)
        print(arm, {s: {k: r[k] for k in ("attempted", "admitted", "quarantined", "flipping", "stable")}
                    for s, r in report["splits"].items()}, flush=True)
    dump(root / "summary.json", summary)


if __name__ == "__main__":
    main()
