"""Score the four registered submissions using the public CLI, including ungraded responses."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

methods = {"fixed": ("clear", 48), "dc": ("abstain", 54),
           "budgeted": ("abstain", 62), "frozen_policy": ("abstain", 47)}
choices = ("clear", "overload", "abstain", "missing")
trial = Path(sys.argv[1])
cli = Path(sys.argv[2]) / "run_study.py"
combined = {}
for method, (unavailable_choice, correct) in methods.items():
    totals = Counter()
    for folder in sorted(trial.glob("case*")):
        record = json.loads((folder / (method + ".json")).read_text())
        entry = folder / (method + ".cli-input.json")
        dest = folder / (method + ".cli-output.json")
        entry.write_text(json.dumps(record["submission"]))
        subprocess.run([sys.executable, str(cli), "score", "--key", str(folder / "key.json"),
                        "--submission", str(entry), "--output", str(dest)], check=True)
        result = json.loads(dest.read_text())
        assert result == record["score"]
        m = result["metrics"]
        counts = {key: m[key] for key in ("cases", "assessed_cases", "correct", "oracle_unavailable")}
        counts.update({choice: m["unavailable_" + choice] for choice in choices})
        assert sum(counts[choice] for choice in choices) == counts["oracle_unavailable"]
        totals.update(counts)
    expected = dict(cases=72, assessed_cases=63, oracle_unavailable=9, correct=correct)
    expected.update({choice: 9 if choice == unavailable_choice else 0 for choice in choices})
    assert dict(totals) == expected, (method, totals, expected)
    combined[method] = dict(totals)
summary = json.dumps(combined, indent=2) + "\n"
print(summary)
(trial / "unavailable-responses.json").write_text(summary)
