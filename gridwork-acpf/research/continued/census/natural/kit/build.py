"""Build the four-repair ZIP from the exact qualified three-patch kit."""
import argparse
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
PREVIOUS = "17f9f7ce46bb3a8e6bd179769a8aa911a39481d00ca4b312a819d08a01265c14"


def build(qualified, output):
    if hashlib.sha256(qualified.read_bytes()).hexdigest() != PREVIOUS:
        raise ValueError("Input is not the qualified three-patch conformance kit")
    with ZipFile(qualified) as archive:
        files = {name:archive.read(name) for name in archive.namelist()
                 if name not in ("README.md","SHA256SUMS.txt")}
    for name, src in (("branch-status.patch", HERE.parent / "branch-status.patch"),
                      ("check_branch_service.py", HERE / "check_branch_service.py"),
                      ("README.md", HERE / "README.md")):
        files[name] = src.read_text(encoding="utf-8").encode("utf-8")
    files["SHA256SUMS.txt"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name,data in sorted(files.items())
    ).encode("ascii")
    with ZipFile(output, "x") as archive:
        for name, data in sorted(files.items()):
            entry = ZipInfo(name, (1980,1,1,0,0,0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("three_patch_zip", type=Path)
    p.add_argument("output", type=Path)
    args=p.parse_args()
    build(args.three_patch_zip,args.output)
