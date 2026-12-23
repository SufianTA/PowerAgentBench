"""Replay the first-pass predictions on both source-bound blind panels."""
import hashlib
import json
import math
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path.insert(0, str(PROJECT / "adapter_review"))
from review import explain_trial


def compare(expected, observed, path):
    if isinstance(expected, dict):
        assert expected.keys() == observed.keys(), path
        for key, value in expected.items():
            compare(value, observed[key], f"{path}.{key}")
    elif isinstance(expected, list):
        assert len(expected) == len(observed), path
        for index, (left, right) in enumerate(zip(expected, observed)):
            compare(left, right, f"{path}[{index}]")
    elif isinstance(expected, float):
        # libm implementations may differ in their last few significant bits.
        assert math.isclose(expected, observed, rel_tol=1e-11, abs_tol=1e-12), (
            path, expected, observed)
    else:
        assert expected == observed, (path, expected, observed)


def verify(input_name, prediction_name, size, input_hash, prediction_hash):
    inputs = PROJECT / "research/diagnostic_extension/challenge" / input_name
    raw = (HERE / prediction_name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == prediction_hash, prediction_name
    frozen = json.loads(raw)
    observed = explain_trial(inputs, tolerance=1e-6, limit=12)
    assert frozen["input_sha256"] == observed["input_sha256"] == input_hash, input_name
    assert len(frozen["rows"]) == len(observed["rows"]) == size, input_name
    for report in (frozen, observed):
        del report["python"]
        for row in report["rows"]:
            del row["elapsed_ns"]
    compare(frozen, observed, input_name)
    print(f"Matched all {size} first-pass field-restoration predictions from {input_name}.")


if __name__ == "__main__":
    verify("inputs.json", "PREDICTIONS.json", 43,
           "b23678415310a94e231e11ff80d6bd7967164f72d7222b11ccd6c2281860db29",
           "b69c3f8be4fce46da53743b52d4102417c67156894b8e1614e034d8b6fc4d3bd")
    verify("cross_root_inputs.json", "CROSS_ROOT_PREDICTIONS.json", 14,
           "5d6d8f7425b7b98a0beff2e9ddcaf3d62c6e3979950c2b40ea668aa5eba5df07",
           "28fa2ccad9e50acb7631770034229558d8da8b27d1b724804f13621f7924e3a5")
