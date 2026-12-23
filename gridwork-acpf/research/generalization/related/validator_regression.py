"""Check the generator active-power comparator at one specific unmodified and patched source revision."""
import argparse
import inspect
import json
import os
from pathlib import Path
import sys
import tempfile

import numpy as np
from scipy.io import loadmat

from native_compare import OUT, STUDY, fixture_cases, native_stock


def run(mode):
    sys.path.insert(0, str(STUDY / "native"))
    import run_panel as native
    from pandapower.converter.pypower.from_ppc import validate_from_ppc

    name = "fixture_01"
    path = Path(inspect.getfile(validate_from_ppc)).resolve()
    if path != (Path(os.environ["PP_SOURCE"]) / "pandapower/converter/pypower/from_ppc.py").resolve():
        raise RuntimeError(f"Wrong comparator was imported: {path}")
    case = fixture_cases()[name]
    source = loadmat(OUT / (name + "-source.mat"), simplify_cells=True)["mpc"]
    if native.source_case(source) != case:
        raise ValueError("MATPOWER did not receive the registered study fixture")
    data = loadmat(OUT / (name + "-matpower.mat"), simplify_cells=True)
    assert data["ok"]
    reference = {"version": "2", "baseMVA": case["baseMVA"],
                 **{k: np.atleast_2d(data["solution"][k]) for k in native.FIELDS}}
    row = {}
    with tempfile.TemporaryDirectory() as tmp, native.running_server(Path(tmp) / "audit.sqlite") as port:
        state = native_stock(native, case, name, reference, port, row)
        restored = native.post(port, case, native.json_observations(state, []), "restored-" + mode)
    controls = row["reading_controls"]
    by_label = {r["label"]: r for r in controls}
    expected = {"clean": True, "generator_P": mode == "original", "generator_Q": False, "branch_P": False}
    assert {k: v["native_match"] for k, v in by_label.items()} == expected
    assert {k: v["decision"] for k, v in by_label.items()} == {
        "clean": "accepted", "generator_P": "inconsistent", "generator_Q": "inconsistent", "branch_P": "inconsistent"}
    assert restored["request_sha256"] == by_label["clean"]["request_sha256"]
    report = {"mode": mode, "revision": os.environ["UPSTREAM_REF"], "runner_commit": os.environ["GITHUB_SHA"],
              "converter_sha256": native.sha(path.read_bytes()), "source_sha256": native.sha(native.encoded(case)),
              "versions": {p: native.metadata.version(p) for p in ("pandapower", "numpy", "scipy", "pandas", "PYPOWER")},
              "controls": controls, "restored_request_sha256": restored["request_sha256"]}
    native.save(OUT / (mode + ".json"), report)
    if mode == "patched":
        original = json.loads((OUT / "original.json").read_bytes())
        for key in ("revision", "source_sha256", "versions", "restored_request_sha256"):
            assert report[key] == original[key]
        assert original["converter_sha256"] != report["converter_sha256"]
        for before, after in zip(original["controls"], report["controls"]):
            assert before["label"] == after["label"] and before["request_sha256"] == after["request_sha256"]
        print("VALIDATOR_CONTROL " + json.dumps({"original": original, "patched": report}, separators=(",", ":")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["original", "patched"])
    run(parser.parse_args().mode)
