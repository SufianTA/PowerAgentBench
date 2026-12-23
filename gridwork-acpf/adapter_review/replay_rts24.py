"""One-command review of two archived IEEE RTS-24 adapter revisions."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from review import ROOT, main as review

ARCHIVES = ROOT / "research/adapter_revision_trial/upstream"


def load(path, version):
    with ZipFile(path) as archive:
        return json.loads(archive.read(version + ".json"))


def exactly_one(seq):
    values = list(seq)
    if len(values) != 1:
        raise ValueError("Expected one and only one matching recorded native solve")
    return values[0]


def run(args):
    archived = load(ARCHIVES / "native-receipts.zip", args.version)
    controls = load(ARCHIVES / "diagnostic-receipts.zip", args.version)
    case = archived["cases"]["case24_ieee_rts"]
    old = exactly_one(r for r in archived["states"]
                      if r["network"] == "case24_ieee_rts" and r["profile"] == args.profile)
    canonical = json.dumps(case, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if hashlib.sha256(canonical).hexdigest() != old["case_sha256"]:
        raise ValueError("Recorded case digest mismatch")
    new = exactly_one(r for r in controls["controls"] if r["profile"] == args.profile
                      and r["controls"] == {"tap": True, "aggregate_pv": args.aggregate_pv})
    if new.get("error"):
        raise ValueError(new["error"])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        c, a, b = [work/n for n in ("case.json", "old.json", "new.json")]
        c.write_bytes(canonical)
        for path, record in ((a,old), (b,new)):
            path.write_text(json.dumps(record["solution"], sort_keys=True, separators=(",",":"),
                                       allow_nan=False) + "\n")
        return review(["diff", str(c), str(a), str(c), str(b), "--old-profile", args.profile,
                       "--new-profile", args.profile, "--old-revision", args.version + ":default",
                       "--new-revision", args.version + (":taps+aggregate-PV" if args.aggregate_pv else ":taps"),
                       "--bundle", str(args.bundle)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="New directory for both source/state pairs and verdicts")
    parser.add_argument("--version", choices=("3.5.5", "3.5.6"), default="3.5.6")
    parser.add_argument("--profile", choices=("basic", "qlim"), default="basic")
    parser.add_argument("--aggregate-pv", action="store_true",
                        help="Compare against the separately declared shared-bus control policy")
    sys.exit(run(parser.parse_args()))
