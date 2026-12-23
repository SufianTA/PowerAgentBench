"""Build the deterministic separate v1.1.0 portable ZIP from the pinned v1 bridge."""
import argparse
import hashlib
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
CATALOG = HERE.parent
GRID = CATALOG.parents[2]
BASE = GRID / "research/diagnostic_extension/arena_bridge/PowerArena_Source_Review.zip"
BASE_SHA256 = "9f57ce5d3c4d1d3072c8c623ab481793280a72d82cebba807ab55dd4763157bc"
EXTRA = "gridwork-acpf/research/source_validation/catalog/"
LAUNCH = """import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / 'gridwork-acpf/research/source_validation/catalog'))
from qualified_reader import main
raise SystemExit(main())
"""


def build(output, base=BASE):
    if hashlib.sha256(base.read_bytes()).hexdigest() != BASE_SHA256:
        raise ValueError("Expected the pinned base reviewer archive")
    with ZipFile(base) as old:
        files = {n: old.read(n) for n in old.namelist() if n != "CONTENTS.sha256"}
    files["base-reviewer-README.md"] = files.pop("README.md")
    files["README.md"] = (HERE / "README.md").read_bytes()
    files["review-export.py"] = LAUNCH.encode()
    for name in ("bus_names_v1.py", "qualified_reader/__init__.py", "qualified_reader/__main__.py"):
        files[EXTRA + name] = (CATALOG / name).read_bytes()
    files = {name: raw.replace(b"\r\n", b"\n") for name, raw in files.items()}
    files["CONTENTS.sha256"] = "".join(
        f"{hashlib.sha256(raw).hexdigest()}  {name}\n" for name, raw in sorted(files.items())
    ).encode()
    with ZipFile(output, "x", compression=ZIP_STORED) as archive:
        for name, raw in sorted(files.items()):
            info = ZipInfo(name, date_time=(2026, 12, 23, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, raw)
    return hashlib.sha256(output.read_bytes()).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--base", type=Path, default=BASE)
    args = parser.parse_args()
    print(build(args.output, args.base))
