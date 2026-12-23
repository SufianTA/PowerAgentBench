"""Require both original inputs and every primary judgment to survive a product update."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT/"adapter_review"))
from review import trial

frozen = json.loads((HERE/"first-pass.json").read_bytes())
current = trial(HERE.parent/"challenge/inputs.json", frozen["tolerance"], 1)
assert frozen["batch_sha256"] == current["batch_sha256"]
assert len(frozen["rows"]) == len(current["rows"]) == 24
for a,b in zip(frozen["rows"], current["rows"]):
    assert (a["id"], a["input_sha256"]) == (b["id"], b["input_sha256"])
    assert a["methods"].keys() == b["methods"].keys()
    for name, old in a["methods"].items():
        new = b["methods"][name]
        for field in ("decision","reason","location","witness"):
            assert old[field] == new[field], (a["id"], name, field)
print("Matched all 96 primary verdicts, witnesses, locations and reasons.")
