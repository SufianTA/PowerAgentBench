"""Freeze all candidate sources before importing any AC solver."""
import argparse
import hashlib
import json
from pathlib import Path

from design import ATTEMPTS, FAMILIES, SEED, group, source_family

HERE = Path(__file__).resolve().parent


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(value, out, sort_keys=True, separators=(",", ":"), allow_nan=False)
        out.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, default=HERE / "frozen")
    dest = parser.parse_args().out_dir
    dest.mkdir(parents=True, exist_ok=False)
    families = {name: source_family(name) for name in FAMILIES}
    manifest = {"seed": SEED, "attempts_per_family": ATTEMPTS,
                "assignments": {name: spec[0] for name, spec in FAMILIES.items()},
                "protocol_files": {f: file_hash(HERE / f) for f in
                                   ("protocol.md", "design.py", "freeze.py", "admit.py")},
                "source_files": {}}
    for arm, count in ATTEMPTS.items():
        filename = f"{arm}_candidates.json"
        groups = [group(name, arm, i, family) for name, family in families.items()
                  for i in range(count)]
        dump(dest / filename, groups)
        manifest["source_files"][filename] = file_hash(dest / filename)
    dump(dest / "manifest.json", manifest)
    print("Frozen manifest SHA256", file_hash(dest / "manifest.json"), flush=True)
    for name, value in manifest["source_files"].items():
        print("Frozen input SHA256", name, value, flush=True)


if __name__ == "__main__":
    main()
