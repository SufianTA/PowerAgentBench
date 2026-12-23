"""Qualify the extracted versioned kit via complete, local PowerArena-format archives."""
import argparse
import base64
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
CATALOG = HERE.parent
sys.path.insert(0, str(CATALOG))
from study import READER, DATA_TREE, MP, git, native_rows, blob
from bus_names_v1 import parse_bus_names
from arena.identity import branch_ids, generator_ids
from example import SOURCE, bundle, csv_data
from qualified_reader.build_kit import BASE, BASE_SHA256, build

KIT = HERE / "PowerArena_Source_Review_Bus_Names_v1.1.0.zip"
KIT_HASH = "2b3e422e5f3f69495e2dd651b202480adcec747155f49dbf307da93f97cffddf"
NAMES = ["case14", "case_ieee30", "case57", "case118", "case145"]
LABELS = b"mpc.bus_name = {\n'Bus 42';\n'Bus 7';\n};\n"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pack(path, members):
    with ZipFile(path, "x") as z:
        for k, v in sorted(members.items()):
            raw = json.dumps(v, sort_keys=True, allow_nan=False) if isinstance(v, dict) else v
            z.writestr(ZipInfo(k, date_time=(2026, 12, 23, 0, 0, 0)), raw)


def invoke(kit, archive, source):
    run = subprocess.run([sys.executable, str(kit / "review-export.py"), archive, source],
                         text=True, capture_output=True)
    if run.returncode not in (0, 2, 3):
        raise RuntimeError(run.stderr)
    receipt = json.loads(run.stdout)
    decision = receipt["solvers"]["reference"]["source_review"]
    return {"exit": run.returncode, "binding": receipt["binding"], "decision": decision["decision"],
            "reason": decision.get("reason"), "source_sha256": receipt["source_sha256"],
            "archive_sha256": receipt["archive_sha256"], "source_reader_version": receipt.get("source_reader_version"),
            "witness_location": decision.get("location")}


def review(tmp, fresh, old, tag, raw, members, want, *, old_expected=None, reason=None):
    folder = tmp / tag
    folder.mkdir()
    source = folder / members["manifest.json"]["case"]
    source.write_bytes(raw)
    archive = folder / "results.zip"
    pack(archive, members)
    record = invoke(fresh, archive, source)
    assert record["exit"] == want, (tag, record)
    assert record["source_reader_version"] == "powerarena-bus-name-reader/1.1.0"
    assert record["source_sha256"] == digest(raw) and record["archive_sha256"] == digest(archive.read_bytes())
    if reason:
        assert reason.lower() in (record["reason"] or "").lower(), (tag, record)
    if want in (0, 2):
        assert record["binding"] == "upload_sha256_and_case_sha256_matched"
    if old_expected is not None:
        prior = invoke(old, archive, source)
        assert prior["exit"] == old_expected, (tag, prior)
        record["base_reader_exit"] = prior["exit"]
        record["base_reader_decision"] = prior["decision"]
    return dict(trial=tag, **record)


def fixture_checks(tmp, fresh, old):
    records = []
    raw = SOURCE + LABELS
    for profile in ("pf-basic-v1", "pf-qlim-v1"):
        for prefix, data, prior in (("original", SOURCE, 0), ("labels", raw, 3)):
            records.append(review(tmp, fresh, old, prefix + "-" + profile, data,
                                  bundle(data, profile), 0, old_expected=prior))
    corrupt = bundle(raw)
    corrupt["reference/branch.csv"] = corrupt["reference/branch.csv"].replace("42-7-2,0,-2,", "42-7-2,0,-7,")
    records.append(review(tmp, fresh, old, "terminal-fault", raw, corrupt, 2))
    assert records[-1]["witness_location"] == "branch:2:from"
    for tag, suffix in [("computed-label", LABELS.replace(b"'Bus 42'", b"upper('Bus 42')")),
                        ("short-list", LABELS.replace(b"'Bus 7';\n", b"")),
                        ("dc-line", LABELS + b"mpc.dcline = [42 7 1];\n"),
                        ("post-assignment", LABELS + b"mpc.bus(1,2) = 1;\n")]:
        data = SOURCE + suffix
        records.append(review(tmp, fresh, old, tag, data, bundle(data), 3))
    records.append(review(tmp, fresh, old, "unbound-source", raw, bundle(SOURCE), 3, reason="upload receipt"))
    restated = bundle(raw)
    restated["report.json"]["cases"][0]["bus_kinds_restated"]["pv_to_pq"] = 1
    records.append(review(tmp, fresh, old, "restated-bus", raw, restated, 3, reason="Restated bus controls"))
    wrong_uid = bundle(raw)
    wrong_uid["reference/branch.csv"] = wrong_uid["reference/branch.csv"].replace("42-7-2,", "unknown-id,")
    records.append(review(tmp, fresh, old, "wrong-uid", raw, wrong_uid, 3, reason="Branch UIDs"))
    return records


def check_import_isolation(fresh, fixture):
    snippet = """
import sys
from pathlib import Path
root, fixture = map(Path, sys.argv[1:3])
sys.path[:0] = [str(root / 'gridwork-acpf/research/source_validation/catalog'),
                str(root / 'gridwork-acpf/research/diagnostic_extension/arena_bridge')]
if sys.argv[3] == 'old-first':
    import bridge
import qualified_reader as qualified
import bridge
archive, source = fixture / 'results.zip', fixture / 'teaching.m'
assert len(qualified.parse_source(source.read_bytes())['bus']) == 2
assert qualified.measure(archive, source)['solvers']['reference']['source_review']['decision'] == 'accepted'
assert bridge.measure(archive, source)['bridge_status'] == 'indeterminate'
"""
    for order in ("old-first", "new-first"):
        subprocess.run([sys.executable, "-c", snippet, fresh, fixture, order], check=True)


def native_members(raw, name, tmp):
    model = parse_bus_names(raw)
    meta = json.loads((tmp / f"{name}.json").read_text())
    assert meta["pf_converged"]
    sol = {k: list(native_rows(tmp, name, "sol." + k, meta["pf_sizes"][k])) for k in ("bus", "gen", "branch")}
    members = bundle(raw)
    filename = name + ".m"
    report, manifest = members["report.json"], members["manifest.json"]
    desc = report["cases"][0]
    manifest["case"] = report["upload"]["filename"] = desc["title"] = filename
    desc["key"] = report["runs"][0]["case"] = name
    desc["counts"] = {k: len(model[k]) for k in sol}
    ids = generator_ids(model)
    lines = branch_ids("", model["branch"])
    assert [b[0] for b in sol["bus"]] == [b[0] for b in model["bus"]]
    assert [g[0] for g in sol["gen"]] == [g[0] for g in model["gen"]]
    assert [(b[0],b[1]) for b in sol["branch"]] == [(b[0],b[1]) for b in model["branch"]]
    # Reverse all exported CSV rosters to exercise UID-based reconstruction.
    def table(key, header, rows):
        members["reference/" + key + ".csv"] = csv_data([header, *reversed(rows)])
    table("bus", ["bus", "vm_pu", "va_deg"], [[int(b[0]),b[7],b[8]] for b in sol["bus"]])
    table("gen", ["gen", "p_mw", "q_mvar"], [[ids[i],g[1],g[2]] for i,g in enumerate(sol["gen"]) if g[7] > 0])
    table("branch", ["branch","p_from_mw","q_from_mvar","p_to_mw","q_to_mvar"],
          [[lines[i],*b[13:17]] for i,b in enumerate(sol["branch"])])
    return members


def qualify(mp, *, fixture_only=False, base=BASE):
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        assert build(tmp / "rebuilt.zip", base) == KIT_HASH and digest(KIT.read_bytes()) == KIT_HASH
        assert KIT.read_bytes() == (tmp / "rebuilt.zip").read_bytes()
        old, fresh = tmp / "old", tmp / "fresh"
        for kit, folder in ((base, old), (KIT, fresh)):
            with ZipFile(kit) as z:
                z.extractall(folder)
                for line in z.read("CONTENTS.sha256").decode().splitlines():
                    sha, member = line.split("  ", 1)
                    assert digest(z.read(member)) == sha
        records = fixture_checks(tmp, fresh, old)
        check_import_isolation(fresh, tmp / "labels-pf-basic-v1")
        if not fixture_only:
            assert git(mp, "rev-parse", "HEAD") == MP and git(mp, "rev-parse", "HEAD:data") == DATA_TREE
            for name in NAMES:
                source = mp / "data" / (name + ".m")
                assert blob(source.read_bytes()) == git(mp, "rev-parse", "HEAD:data/" + source.name)
            for file in ("cases.txt", "selected.txt"):
                (tmp / file).write_text("\n".join(NAMES) + "\n")
            env = dict(os.environ, CATALOG_MATPOWER=str(mp), CATALOG_SCRATCH=directory)
            subprocess.run(["octave-cli","--quiet","--no-init-file","--path",str(CATALOG),"--eval","native()"], env=env, check=True)
            for name in NAMES:
                raw = (mp / "data" / (name + ".m")).read_bytes()
                records.append(review(tmp, fresh, old, name + "-basic", raw, native_members(raw,name,tmp), 0, old_expected=3))
            for name in ("case33bw", "case2736sp", "case_ACTIVSg200"):
                source = mp / "data" / (name + ".m")
                raw = source.read_bytes()
                assert blob(raw) == git(mp, "rev-parse", "HEAD:data/" + source.name)
                # Parser stops before table/count binding. Capture that specific gate.
                record = review(tmp, fresh, old, name + "-source-decline", raw, bundle(raw), 3, old_expected=3)
                assert "counts" not in record["reason"].lower() and record["binding"] == "unconfirmed"
                records.append(record)
    return {"schema":"qualified-bus-name-reviewer/v1", "kit_sha256":KIT_HASH, "base_sha256":BASE_SHA256,
            "public_api_import_orders_checked":["base_first","qualified_first"],
            "input_origin":"Local PowerArena-format ZIPs; native MATPOWER solves for five stock cases.",
            "matpower_commit":MP, "outcomes":dict(Counter(r["decision"] for r in records)), "trials":records}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matpower", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fixture-only", action="store_true")
    parser.add_argument("--base", type=Path, default=BASE)
    args = parser.parse_args()
    result = qualify(args.matpower.resolve(), fixture_only=args.fixture_only, base=args.base)
    raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    args.output.write_bytes(raw)
    print(result["outcomes"])
    print("QUALIFIED_READER_GZIP=" + base64.b64encode(gzip.compress(raw, mtime=0)).decode())
