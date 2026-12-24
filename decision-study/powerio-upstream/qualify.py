"""Verify the unmodified writer fails the ownership assertion, then run the port."""
import argparse
from pathlib import Path
import subprocess
import tempfile


PIN = "33533b1b697b36e6d905f1d9324c9fe2bb6a4b89"
TEST = "writer_maps_parallel_transformer_charging_to_source_ends"


def ownership_test(root):
    result = subprocess.run(["cargo", "test", "--locked", "-p", "powerio-tx", "--lib", TEST, "--",
                             "--nocapture"], cwd=root, capture_output=True, text=True)
    output = result.stdout + result.stderr
    print(output)
    return result.returncode, output


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("checkout", type=Path)
    root = cli.parse_args().checkout.resolve()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if head != PIN or subprocess.check_output(["git", "status", "--porcelain"], cwd=root).strip():
        raise SystemExit("Expected a clean disposable checkout at " + PIN)
    patch = Path(__file__).with_name("terminal-ownership.patch").resolve()
    subprocess.run(["git", "apply", "--check", str(patch)], cwd=root, check=True)
    lines = patch.read_text(encoding="utf-8").splitlines(keepends=True)
    locator = next(i for i, line in enumerate(lines) if line.startswith("+    fn " + TEST))
    start = max(i for i in range(locator) if lines[i].startswith("@@"))
    end = next((i for i in range(locator + 1, len(lines)) if lines[i].startswith(("@@", "diff --git"))), len(lines))
    header = max(i for i in range(start) if lines[i].startswith("diff --git"))
    body = next(i for i in range(header + 1, start + 1) if lines[i].startswith("@@"))
    with tempfile.TemporaryDirectory() as tmp:
        test_patch = Path(tmp) / "test-only.patch"
        test_patch.write_text("".join(lines[header:body] + lines[start:end]), encoding="utf-8", newline="\n")
        subprocess.run(["git", "apply", str(test_patch)], cwd=root, check=True)
        rc, stock = ownership_test(root)
        if rc == 0 or "test result: FAILED. 0 passed; 1 failed" not in stock or "left: Null" not in stock:
            raise SystemExit("Unexpected stock result; expected a missing terminal ownership mapping")
        subprocess.run(["git", "apply", "--reverse", str(test_patch)], cwd=root, check=True)
    subprocess.run(["git", "apply", str(patch)], cwd=root, check=True)
    rc, fixed = ownership_test(root)
    if rc or "test result: ok. 1 passed; 0 failed" not in fixed or "POWERIO_PARALLEL_MAP=" not in fixed:
        raise SystemExit("Patched source-end ownership check did not pass")


if __name__ == "__main__":
    main()
