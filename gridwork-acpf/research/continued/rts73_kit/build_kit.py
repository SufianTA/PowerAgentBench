"""Build the portable RTS-73 kit from the release checkout and pinned original case."""

import argparse
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
ORIGINAL_SHA = "fe8f15a2391e2c92138b712d146b04c038f0727e8e9220e1c6065507ea12a22c"
KIT_NAME = "PowerGrid_RTS73_Study_Kit.zip"


def digest(content):
    return hashlib.sha256(content).hexdigest()


def build_pack(research, original_case, out):
    original = original_case.read_bytes()
    if digest(original) != ORIGINAL_SHA:
        raise ValueError("Expected the exact pinned PGLib v23.07 input")
    control = research / "redispatch_control"
    screen = research / "dispatch_screen"
    members = {
        "README.md": (HERE / "KIT_GUIDE.md").read_bytes(),
        "LICENSE": (research.resolve().parents[2] / "LICENSE").read_bytes(),
        "replay_study.py": (HERE / "replay_study.py").read_bytes(),
        "cases/pglib_opf_case73_ieee_rts.m": original,
        "code/screen.py": (screen / "screen.py").read_bytes(),
        "records/case73.json": (screen / "case73.json").read_bytes(),
    }
    for name in ("witness.py", "verify.py", "verify_case_archive.py"):
        members["code/" + name] = (control / name).read_bytes()
    for name in ("evidence.json.gz", "endpoints.json"):
        members["records/" + name] = (control / name).read_bytes()
    for name in ("cold_observations.json.gz", "cold_endpoints.json"):
        members["records/" + name] = (control / "cold_start" / name).read_bytes()
    members["records/allocation.json"] = (control / "allocation/allocation.json").read_bytes()
    members["code/intervals.py"] = (control / "allocation/intervals.py").read_bytes()
    members["code/allocation_analysis.py"] = (control / "allocation/analyze.py").read_bytes()
    members["code/cold_analysis.py"] = (control / "cold_start/endpoints.py").read_bytes()
    members["study/PROTOCOL.md"] = (control / "PROTOCOL.md").read_bytes()
    case_bundle = control / "PowerGrid_RTS73_Redispatch_Cases.zip"
    members["cases/" + case_bundle.name] = case_bundle.read_bytes()
    with ZipFile(case_bundle) as case_archive:
        for name in ("rts73_redispatched.m", "rts73_redispatched_reverse.m", "PGLIB_LICENSE.txt", "README.md"):
            member = "CASE_GUIDE.md" if name == "README.md" else name
            members["cases/" + member] = case_archive.read(name)

    manifest = {name: digest(content) for name, content in sorted(members.items())}
    members["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    buf = io.BytesIO()
    with ZipFile(buf, "w") as archive:
        for name, content in sorted(members.items()):
            info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, content)
    out.mkdir(parents=True, exist_ok=True)
    (out / KIT_NAME).write_bytes(buf.getvalue())
    (out / "SHA256SUMS.txt").write_text(f"{digest(buf.getvalue())}  {KIT_NAME}\n", encoding="ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original_case", type=Path)
    parser.add_argument("output_directory", type=Path)
    parser.add_argument("--research-root", type=Path, default=HERE.parent)
    args = parser.parse_args()
    build_pack(args.research_root, args.original_case, args.output_directory)
