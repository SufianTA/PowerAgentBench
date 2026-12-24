"""Check the native receipt reader rejects malformed or substituted public data."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from matpower_cases import compare


def run(inputs_path, readings_path):
    inputs = json.loads(inputs_path.read_bytes())
    readings = json.loads(readings_path.read_bytes())
    with TemporaryDirectory() as directory:
        root = Path(directory)
        source, native, summary = (root / name for name in ("source.json", "native.json", "summary.json"))

        def evaluate(records, observations):
            source.write_text(json.dumps(records), encoding="utf-8")
            native.write_text(json.dumps(observations), encoding="utf-8")
            return compare(source, native, summary)

        def rejects(records, observations, reason):
            try:
                evaluate(records, observations)
            except ValueError as error:
                if reason in str(error):
                    return
                raise
            raise AssertionError(f"Accepted invalid input: {reason}")

        rejects([], [], "48 distinct")
        rejects([inputs[0]] * 48, readings, "48 distinct")
        rejects(list(reversed(inputs)), readings, "frozen panel")
        changed = deepcopy(inputs)
        changed[0]["network_input"]["limit_mva"] += 1
        rejects(changed, readings, "frozen panel")
        rejects(inputs, readings[:-1], "cover all")
        rejects(inputs, list(reversed(readings)), "ID mismatch")
        rejects(inputs, [dict(readings[0], success="false"), *readings[1:]], "JSON boolean")
        rejects(inputs, [dict(readings[0], terminals=[True, 0, 0, 0]), *readings[1:]], "terminal vector")

        partial = [dict(readings[0], success=False, terminals=[]), *readings[1:]]
        if evaluate(inputs, partial) or json.loads(summary.read_bytes())["cases_passed"] != len(inputs) - 1:
            raise AssertionError("A failed native solve must stay in the denominator")
        print("Eight malformed exchanges rejected. One failed solve preserved as 47 of 48.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("readings", type=Path)
    args = parser.parse_args()
    run(args.inputs, args.readings)
