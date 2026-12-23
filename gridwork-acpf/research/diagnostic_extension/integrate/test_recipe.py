"""Exercise the adopter command with generated data in a disposable directory."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent


def main(kit, generator):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        shutil.copyfile(kit, root / "kit.zip")
        subprocess.run([sys.executable, "-I", str(generator), "sample"], cwd=root, check=True)
        source = "sample/teaching.m"
        archive = "sample/results.zip"
        (root / "other.m").write_bytes((root / source).read_bytes() + b"\n")

        with ZipFile(root / archive) as original, ZipFile(root / "changed.zip", "w") as changed:
            for member in original.infolist():
                data = original.read(member)
                if member.filename == "reference/branch.csv":
                    old = b"42-7-2,0,-2,0,-2"
                    if data.count(old) != 1:
                        raise ValueError("Unexpected generated fixture")
                    data = data.replace(old, b"42-7-2,0,3,0,-2")
                changed.writestr(member, data)

        (root / "changed-kit.zip").write_bytes((root / "kit.zip").read_bytes() + b"\n")
        cases = [
            ("accepted", "kit.zip", archive, source, 0),
            ("inconsistent", "kit.zip", "changed.zip", source, 2),
            ("indeterminate", "kit.zip", archive, "other.m", 3),
            ("digest-mismatch", "changed-kit.zip", archive, source, 1),
        ]
        for label, bundle, results, model, expected in cases:
            receipt = root / (label + ".json")
            process = subprocess.run(
                [sys.executable, "-I", str(HERE / "review-private.py"), bundle, results, model, receipt.name],
                cwd=root, capture_output=True, text=True,
            )
            if process.returncode != expected or process.stdout:
                raise RuntimeError(f"{label}: unexpected status {process.returncode} or stdout")
            if label == "digest-mismatch":
                if receipt.exists() or "SHA-256 mismatch" not in process.stderr:
                    raise RuntimeError("Expected a digest refusal before the review")
            else:
                data = json.loads(receipt.read_text(encoding="utf-8"))
                if data["solvers"]["reference"]["source_review"]["decision"] != label:
                    raise RuntimeError(f"{label}: incorrect receipt")
            print(f"{label}: exit {expected}")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
