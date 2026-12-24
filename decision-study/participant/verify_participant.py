"""Replay a precommitted AI-authored policy against the public calibration panels."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from evaluate import make_panel, score
from oracle import build_suite, solve
from replay import HOLDOUT, SEED
from run_study import run_agent

EXPECTED = "609cbbf9b3a2b0fa090e84d7d8942030fbec28be495a242fd04bf1e89003cdec"


def main(directory):
    policy = directory / "policy.py"
    if sha256(policy.read_bytes()).hexdigest() != EXPECTED:
        raise SystemExit("Frozen policy source differs")
    groups = build_suite()
    for split in ("development", "holdout"):
        panel, key = make_panel(groups, HOLDOUT, split, solve, seed=SEED)
        archived = json.loads((directory / (split+"-ai.submission.json")).read_bytes())
        saved_score = json.loads((directory / (split+"-ai.score.json")).read_bytes())
        if score(key, archived) != saved_score:
            raise SystemExit("Archived submission or score failed verification: "+split)
        new = run_agent(panel, [sys.executable, str(policy)])
        new_score = score(key, new)
        if (new["decisions"] != archived["decisions"]
                or set(new["observations"]) != set(archived["observations"])
                or new_score != saved_score):
            raise SystemExit("Participant replay differs: "+split)
        result = new_score["metrics"]
        print(split, result["correct"], "/", result["cases"], "correct;",
              result["correct_flip_pairs"], "/", result["flip_pairs"], "flips;",
              new_score["recorded_queries"], "official inspections")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("participant", type=Path)
    main(parser.parse_args().participant.resolve())
