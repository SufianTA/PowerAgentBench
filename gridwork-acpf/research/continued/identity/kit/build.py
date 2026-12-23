"""Build the three-patch conformance kit from the original sealed release and study."""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
PIN = "6df54aa214956912ad155b502ca6e45bdfeabb429cfb23f2af98afa775c67472"
NAME = "PowerGrid_Converter_Conformance_Kit.zip"
KEEP = ("LICENSE", "PANDAPOWER_LICENSE.txt", "online-representative.patch", "generator-active-power.patch",
        "test_native_roles.py", "test_generator_readings.py", "transformer-reference.diff", "check_regressions.py")


def build(original, destination):
    if hashlib.sha256(original.read_bytes()).hexdigest() != PIN:
        raise ValueError("Expected exact release 1.1.0 converter regression kit")
    with ZipFile(original) as archive:
        files = {name: archive.read(name) for name in KEEP}
    for name, path in {"README.md": HERE / "README.md", "run.py": HERE / "run.py",
                       "quantity_trial.py": HERE.parent / "trial.py",
                       "quantity-tolerances.patch": HERE.parent / "quantity-tolerances.patch"}.items():
        files[name] = path.read_text(encoding="utf-8").encode("utf-8")
    files["SHA256SUMS.txt"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())
    ).encode("ascii")
    with ZipFile(destination, "x") as archive:
        for name, data in sorted(files.items()):
            info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("original", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    build(args.original, args.output)
