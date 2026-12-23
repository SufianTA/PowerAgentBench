"""Verify the exact regression outcomes against a source checkout."""
import argparse
import inspect
from pathlib import Path
import subprocess
import sys
import unittest


UPSTREAM_REVISION = "9860f086ccfa9b3a578b5a7c5c6a536e832fa183"
CONVERTER = "pandapower/converter/pypower/from_ppc.py"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("stock", "patched"))
    parser.add_argument("checkout", type=Path)
    args = parser.parse_args()
    checkout = args.checkout.resolve()
    revision = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
    if revision != UPSTREAM_REVISION:
        parser.error(f"expected pandapower {UPSTREAM_REVISION}, found {revision}")
    sys.path.insert(0, str(checkout))
    from pandapower.converter.pypower.from_ppc import from_ppc

    if Path(inspect.getfile(from_ppc)).resolve() != checkout / CONVERTER:
        parser.error("the imported converter did not come from the supplied checkout")
    if args.mode == "stock":
        subprocess.run(["git", "-C", str(checkout), "diff", "--quiet", "HEAD", "--"], check=True)

    suite = unittest.defaultTestLoader.loadTestsFromNames(["test_native_roles", "test_generator_readings"])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    role_test = "test_native_roles.OnlineRepresentative.test_online_unit_keeps_role_and_source_rows"
    expected_failures = {
        role_test + " (kind='pv', offline_first=True)": "'sgen' != 'gen'",
        role_test + " (kind='ref', offline_first=True)": "'sgen' != 'ext_grid'",
        "test_generator_readings.GeneratorReadings.test_generator_p":
            "validator accepted +1 in res_ext_grid.p_mw",
    } if args.mode == "stock" else {}
    failures = {case.id(): trace for case, trace in result.failures}
    if (result.testsRun != 5 or result.errors or result.skipped or
            failures.keys() != expected_failures.keys() or
            any(message not in failures[test] for test, message in expected_failures.items())):
        return 1
    if args.mode == "stock":
        print("Confirmed both stock regressions: offline-first PV/REF roles and a false generator-P match.")
    else:
        print("Both repairs passed, including source-row permutations, clean readings and negative controls.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
