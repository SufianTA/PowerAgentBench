"""Build the contributor archive reproducibly using Python's standard library."""
import argparse
from pathlib import Path
import zipfile


HERE = Path(__file__).resolve().parent
ARCHIVE = "PowerGrid_Converter_Regression_Kit.zip"


def build(root, output):
    general = root / "gridwork-acpf/research/generalization"
    sources = {
        "LICENSE": root / "LICENSE",
        "PANDAPOWER_LICENSE.txt": general / "roles/PANDAPOWER_LICENSE.txt",
        "online-representative.patch": general / "roles/online-representative.patch",
        "generator-active-power.patch": general / "related/generator-active-power.patch",
        "test_native_roles.py": general / "roles/test_native_roles.py",
        **{name: HERE / name for name in (
            "README.md", "check_regressions.py", "test_generator_readings.py", "transformer-reference.diff"
        )},
    }
    with zipfile.ZipFile(output, "w") as archive:
        for name, path in sorted(sources.items()):
            # Fixed metadata and stored entries keep the bytes independent of
            # the platform, compression-library version and source checkout date.
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, path.read_text(encoding="utf-8").encode("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parents[3])
    parser.add_argument("--output", type=Path, default=HERE / ARCHIVE)
    args = parser.parse_args()
    build(args.root, args.output)
