"""Run expected failures and fixed native converter tests in an unused checkout."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from xml.etree import ElementTree


PIN = "9860f086ccfa9b3a578b5a7c5c6a536e832fa183"
HERE = Path(__file__).resolve().parent
SLICES = {
    "01-online-regulator": ("online_regulator", 2, 2),
    "02-measured-generation": ("measured_generation", 2, 1),
    "03-validation-units": ("validation_units", 8, 6),
    "04-branch-service": ("service_state", 6, 4),
}


def revision(root):
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()


def test(root, modules, xml_path):
    cmd = [sys.executable, "-m", "pytest", "-q", "--maxfail=0", "--tb=short",
           "--junitxml", str(xml_path), *modules]
    result = subprocess.run(cmd, cwd=root, check=False)
    tests = []
    for case in ElementTree.parse(xml_path).getroot().iter("testcase"):
        status = next((name for name in ("error", "failure", "skipped") if case.find(name) is not None), "pass")
        marker = case.find(status)
        detail = marker.get("message", "") if marker is not None else ""
        tests.append({"name": case.attrib["name"], "module": case.attrib["classname"], "status": status,
                      "detail": detail.partition("\n")[0]})
    return result.returncode, tests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("slice", choices=[*SLICES, "all"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = args.checkout.resolve()
    if revision(root) != PIN or subprocess.check_output(["git", "status", "--porcelain"], cwd=root).strip():
        raise SystemExit("Expected a clean disposable checkout at " + PIN)
    selected = list(SLICES) if args.slice == "all" else [args.slice]
    tests = {item: "test/converter/test_from_ppc_" + SLICES[item][0] + ".py" for item in selected}
    patches = {name: HERE / (name + ".patch") for name in selected}
    for name in selected:
        subprocess.run(["git", "apply", "--check", str(patches[name])], cwd=root, check=True)
        subprocess.run(["git", "apply", "--include=" + tests[name], str(patches[name])], cwd=root, check=True)
    with tempfile.TemporaryDirectory() as dirname:
        temp = Path(dirname)
        stock_code, stock = test(root, list(tests.values()), temp / "stock.xml")
        for name, target in tests.items():
            rows = [row for row in stock if row["module"].endswith(Path(target).stem)]
            expected_count, expected_failures = SLICES[name][1:]
            errors = [r for r in rows if r["status"] not in {"failure", "pass"}]
            failed = [r for r in rows if r["status"] == "failure"]
            if (stock_code != 1 or len(rows) != expected_count or len(failed) != expected_failures
                    or errors or any("assert" not in r["detail"] for r in failed)):
                raise RuntimeError(f"Unrecognized stock outcome for {name}: {rows}")
        for name in selected:
            subprocess.run(["git", "apply", "--exclude=" + tests[name], str(patches[name])], cwd=root, check=True)
        fixed_code, fixed = test(root, [*tests.values(), "test/converter/test_from_ppc.py"], temp / "fixed.xml")
    failing = [r for r in fixed if r["status"] in {"error", "failure"}]
    if fixed_code or failing:
        raise RuntimeError(f"Patched upstream importer suite failed: {failing}")
    patched_cases = [r for r in fixed if any(r["module"].endswith(Path(path).stem) for path in tests.values())]
    if len(patched_cases) != len(stock) or any(row["status"] != "pass" for row in patched_cases):
        raise RuntimeError("A targeted native regression did not pass on the patched importer")
    payload = {"base": PIN, "slice": args.slice, "python": platform.python_version(), "os": platform.system(),
               "patch_sha256": {name: hashlib.sha256(p.read_bytes()).hexdigest() for name, p in patches.items()},
               "stock": stock, "fixed": fixed}
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
