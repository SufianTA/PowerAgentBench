"""Reproduce all three targeted native converter regressions in an explicit checkout."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
UPSTREAM = "9860f086ccfa9b3a578b5a7c5c6a536e832fa183"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("stock", "released", "fixed"))
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--receipt", type=Path,
                        help="Save all 24 local native decisions and the converter source digest to a new file.")
    args = parser.parse_args()
    root = args.checkout.resolve()
    # This first runner verifies the exact git revision and imported converter,
    # checks for a clean stock checkout, and enforces exact expected test failures.
    original_mode = "stock" if args.mode == "stock" else "patched"
    subprocess.run([sys.executable, str(HERE / "check_regressions.py"), original_mode, str(root)], check=True)
    source_env = dict(os.environ)
    source_env["PYTHONPATH"] = os.pathsep.join([str(root), source_env.get("PYTHONPATH", "")])
    source_env.update(UPSTREAM=UPSTREAM, GITHUB_SHA="portable-checkout", GITHUB_RUN_ID="local")
    study_arm = "quantity" if args.mode == "fixed" else args.mode
    with TemporaryDirectory() as temporary:
        output = Path(temporary) / "readings.json"
        subprocess.run([sys.executable, str(HERE / "quantity_trial.py"), study_arm, str(HERE), str(output)],
                       check=True, env=source_env)
        if args.receipt:
            with args.receipt.open("xb") as handle:
                handle.write(output.read_bytes())


if __name__ == "__main__":
    main()
