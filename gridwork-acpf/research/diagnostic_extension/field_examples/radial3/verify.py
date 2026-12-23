"""Regenerate the fixtures and compare a review CLI's actual exit status and JSON with the oracle."""

import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reviewer", type=Path, help="Path to review-export.py or arena_bridge/bridge.py")
    reviewer = parser.parse_args().reviewer.resolve(strict=True)
    oracle = json.loads((HERE / "oracle.json").read_bytes())
    with TemporaryDirectory() as temp:
        rebuilt = Path(temp) / "rebuilt"
        subprocess.run([sys.executable, str(HERE / "generate.py"), str(rebuilt)], check=True)
        for name in ("radial3.m", *oracle["runs"]):
            require((rebuilt / name).read_bytes() == (HERE / "inputs" / name).read_bytes(),
                    f"{name} differs from the published input")
        for name, expected in oracle["runs"].items():
            run = subprocess.run([sys.executable, str(reviewer), str(rebuilt / name), str(rebuilt / "radial3.m")],
                                 capture_output=True, text=True)
            require(run.returncode == expected["cli_exit"],
                    f"{name} exit {run.returncode}, expected {expected['cli_exit']}: {run.stderr}")
            receipt = json.loads(run.stdout)
            verdict = receipt["solvers"]["rectangular-reference"]["source_review"]
            require(verdict["decision"] == expected["source_decision"], f"{name} decision differs from oracle")
            require(receipt["binding"] == "upload_sha256_and_case_sha256_matched", f"{name} source binding")
            if "signed_error_mvar" in expected:
                witness = verdict["witness"]
                expected_location = f"branch:{expected['source_branch_row_one_based']}:{expected['terminal']}"
                require(verdict["failing_checks"] == ["reported_terminal_powers_pu"], f"{name} failing checks")
                require(witness["location"] == expected_location and witness["source_buses"] == [24, 57]
                        and witness["quantity"] == "terminal_Q" and witness["unit"] == "MVAr", f"{name} witness")
                for field, reference in (("expected", "expected_mvar"), ("observed", "reported_mvar"),
                                         ("absolute_residual", "signed_error_mvar")):
                    require(math.isclose(witness[field], expected[reference], rel_tol=0,
                                         abs_tol=oracle["check_abs_tolerance_mva"]), f"{name} {field}")
                require(math.isclose(witness["normalized_residual"], expected["absolute_error_pu"], rel_tol=0,
                                     abs_tol=oracle["check_abs_tolerance_mva"] / oracle["base_mva"]),
                        f"{name} normalized residual")
            print(f"{name}: {verdict['decision']} (exit {run.returncode})")


if __name__ == "__main__":
    main()
