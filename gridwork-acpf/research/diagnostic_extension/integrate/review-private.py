"""Run the digest-pinned PowerArena reviewer on local files (Python 3.10+)."""
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

KIT_SHA256 = "46ee57302bb9466caea05e6b2f20ab2ae2b5e6a5cf0a5651d0d307fddf1c5c8a"


def main():
    if len(sys.argv) != 5:
        print("Usage: review-private.py KIT.zip RESULTS.zip ORIGINAL.m NEW_RECEIPT.json", file=sys.stderr)
        return 1
    kit, results, original, receipt = sys.argv[1:]
    os.umask(0o077)
    try:
        data = Path(kit).read_bytes()
        if hashlib.sha256(data).hexdigest() != KIT_SHA256:
            print("Reviewer kit SHA-256 mismatch.", file=sys.stderr)
            return 1
        with tempfile.TemporaryDirectory() as scratch:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                archive.extractall(scratch)
            review = Path(scratch) / "review-export.py"
            status = subprocess.run(
                [sys.executable, "-I", str(review), "--output", receipt, "--", results, original],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            ).returncode
            if status in (0, 2, 3):
                return status
    except OSError:
        pass
    print("Review could not run. Check the kit path and use a fresh, writable receipt path.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
