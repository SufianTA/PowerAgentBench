"""Build a static browser workspace from the checked-out solver and study sources."""
import argparse
from pathlib import Path
from shutil import copy2, copytree

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("destination", type=Path)
    target = ap.parse_args().destination.resolve()
    if target == ROOT or target.is_relative_to(ROOT / "web"):
        ap.error("Choose an output directory outside the web source")
    copytree(ROOT / "web", target, dirs_exist_ok=True)
    (target / "runtime").mkdir(exist_ok=True)
    for src in (ROOT.parent / "solver.py", ROOT.parent / "audit.py", ROOT / "study.py"):
        copy2(src, target / "runtime" / src.name)
