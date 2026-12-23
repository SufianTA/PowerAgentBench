"""Assemble the two tested kits, research note and auditable numerical evidence."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
PRODUCTS = {
    "operators/PowerGrid_Branch_Operator_Kit.zip": "192dbcfbcd18d9728784dd6fbbf7c6f84cae3cb876d6796f281dc3dc478287ff",
    "maintainer/PowerGrid_Converter_Regression_Kit.zip": "6df54aa214956912ad155b502ca6e45bdfeabb429cfb23f2af98afa775c67472",
    "PowerGrid_Generator_Study.pdf": "f628e9012ab291c5e4d84a5489bf7c588d68034b8470a1081f2475faab397ccf",
}
SECTIONS = ("control", "external", "related", "roles", "operators", "maintainer", "arena_path", "analytic", "arena_hosted")
FORMATS = {".py", ".m", ".json", ".csv", ".md", ".patch", ".diff", ".txt"}
GUIDES = ("README.md", "RELEASE.md", "REPRODUCE.md", "thresholds.py", "thresholds.csv")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checksums(files):
    return "".join(f"{digest(body)}  {name}\n" for name, body in sorted(files.items()))


def evidence_files():
    files = {name: (HERE / name).read_bytes() for name in GUIDES}
    for section in SECTIONS:
        folder = HERE / section
        if not folder.is_dir():
            raise FileNotFoundError(folder)
        for path in sorted(folder.rglob("*")):
            if path.is_file() and path.suffix in FORMATS:
                files[path.relative_to(HERE).as_posix()] = path.read_bytes()
    files["LICENSE"] = (HERE.parents[2] / "LICENSE").read_bytes()
    files["EVIDENCE_SHA256SUMS.txt"] = checksums(files).encode("ascii")
    return files


def archive_files(destination, files):
    with ZipFile(destination, "x") as archive:
        for name, body in sorted(files.items()):
            entry = ZipInfo(name, date_time=(2026, 12, 23, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            entry.compress_type = ZIP_DEFLATED
            archive.writestr(entry, body)


def generator_inputs():
    source = HERE / "arena_path"
    ledger = (source / "arena-path.json").read_bytes()
    rows = json.loads(ledger)["cases"]
    files = {"offline-reference.json": ledger, "README.md": (source / "TRY.md").read_bytes(),
             "LICENSE": (HERE.parents[2] / "LICENSE").read_bytes()}
    for name in ("ledger.json", "verify.py"):
        files["hosted/" + name] = (HERE / "arena_hosted" / name).read_bytes()
    expected = {f"{bus}_{order}_first" for bus in ("pv", "ref") for order in ("offline", "online")}
    if set(rows) != expected:
        raise ValueError("Unexpected fixture roster")
    for name, record in rows.items():
        filename = name + ".m"
        data = (source / "fixtures" / filename).read_bytes()
        if digest(data) != record["source_sha256"] or len(data) != record["source_bytes"]:
            raise ValueError(f"Source bytes differ from the native run: {filename}")
        files[filename] = data
    files["CASE_SHA256SUMS.txt"] = checksums(files).encode("ascii")
    return files


def build(output):
    output.mkdir(exist_ok=False)
    for name, expected in PRODUCTS.items():
        source = HERE / name
        if digest(source.read_bytes()) != expected:
            raise ValueError(f"Unexpected release file digest: {name}")
        shutil.copyfile(source, output / source.name)
    archive_files(output / "PowerArena_Generator_Order_Cases.zip", generator_inputs())
    archive_files(output / "PowerGrid_Generalization_Evidence.zip", evidence_files())
    manifest = checksums({path.name: path.read_bytes() for path in output.iterdir()})
    (output / "SHA256SUMS.txt").write_bytes(manifest.encode("ascii"))
    print(manifest, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
