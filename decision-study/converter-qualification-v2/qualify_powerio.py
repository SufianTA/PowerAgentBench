"""Repeat the source and sidecar comparison in a clean pinned PowerIO checkout."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    checkout = args.checkout.resolve()
    output = args.output.resolve()
    output.mkdir()
    evidence = Path(__file__).resolve().parent
    base = "33533b1b697b36e6d905f1d9324c9fe2bb6a4b89"
    if git(checkout, "rev-parse", "HEAD") != base or git(checkout, "status", "--porcelain"):
        raise SystemExit("Expected the clean pinned original checkout")
    source = checkout / "powerio-tx/src/format/pandapower.rs"
    marker = "    #[test]\n    fn writer_substitutes_one_kv_for_zero_base_kv()"
    raw = source.read_text(encoding="utf-8")
    fixture = (evidence / "charging_fixture.rs").read_text(encoding="utf-8")
    for condition in ("stock", "candidate"):
        if condition == "candidate":
            source.write_text(raw, encoding="utf-8")
            git(checkout, "apply", str(evidence.parent / "pr-sources/powerio.patch"))
        current = source.read_text(encoding="utf-8")
        assert current.count(marker) == 1
        source.write_text(current.replace(marker, fixture + "\n\n" + marker), encoding="utf-8")
        witness = output / condition
        witness.mkdir()
        command = ["cargo", "test", "--locked", "-p", "powerio-tx", "--lib",
                   "asymmetric_source_ends_and_legacy_sidecar"]
        run = subprocess.run(command, cwd=checkout, env={**os.environ, "POWERIO_WITNESS": str(witness)})
        # A stock failure is expected only after the native and sidecar assertions/writes.
        assert (run.returncode == 0) == (condition == "candidate")
        for file in ("native.json", "sidecar.json"):
            assert (witness / file).is_file()

    original = (output / "stock/native.json").read_bytes()
    updated = (output / "candidate/native.json").read_bytes()
    assert original == updated, "the native writer's physical output changed"
    stock_sidecar = json.loads((output / "stock/sidecar.json").read_text(encoding="utf-8"))
    candidate = json.loads((output / "candidate/sidecar.json").read_text(encoding="utf-8"))
    # Legacy field projection is the behavior of a reader that ignores unknown fields.
    # Strict closed-schema consumers require a maintainer decision.
    for uid in ["from-only", "to-only"]:
        assert "terminal_charging" not in stock_sidecar["branch"][uid]
        del candidate["branch"][uid]["terminal_charging"]
    assert candidate == stock_sidecar
    receipt = {"base": base, "stock_omitted_both_owners": True, "candidate_matched_both_owners": True,
               "native_bytes_identical": True, "legacy_projection_identical": True,
               "native_bytes": len(original), "native_sha256": hashlib.sha256(original).hexdigest()}
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
