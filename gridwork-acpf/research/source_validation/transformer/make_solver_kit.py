"""Build the reproducible source-metered solver distribution from the checkout."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
PRODUCT = HERE.parents[2]
NAME = "PowerGrid_Metered_Solver_v1.0.0.zip"


def build():
    members = {name: HERE / name for name in (
        "solve.py", "transformer.py", "example.json", "requirements.txt", "KIT.md")}
    members.update({
        "measure.py": PRODUCT / "research/adapter_revision_trial/upstream/measure.py",
        "audit.py": PRODUCT / "audit.py",
        "regulation_audit/check.py": PRODUCT / "regulation_audit/check.py",
        "LICENSE": PRODUCT.parent / "LICENSE",
    })
    contents = {name: path.read_bytes().replace(b"\r\n", b"\n") for name, path in members.items()}
    contents["CONTENTS.sha256"] = "".join(
        f"{sha256(contents[name]).hexdigest()}  {name}\n" for name in sorted(contents)
    ).encode("ascii")
    dest = HERE / NAME
    with ZipFile(dest, "w", compression=ZIP_STORED) as archive:
        for name, data in sorted(contents.items()):
            entry = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)
    print(f"{sha256(dest.read_bytes()).hexdigest()}  {dest.name}")
    return dest


if __name__ == "__main__":
    build()
