"""Compare regression outcomes on the original converter and on the four candidate patches."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET


def run(repo, *args):
    subprocess.run(args, cwd=repo, check=True)


def main():
    repo = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]).resolve()
    out.mkdir()
    evidence = Path(__file__).resolve().parent
    patches = sorted((evidence.parent / "converter-upstream").glob("*.patch"))
    base = "9860f086ccfa9b3a578b5a7c5c6a536e832fa183"
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip() == base
    assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=repo)
    assert len(patches) == 4
    target = repo / "test/converter"
    shutil.copyfile(evidence / "test_public_converter.py", target / "test_public_converter.py")
    run(repo, "git", "apply", "--include=test/*", str(patches[3]))
    failures = {
        "test_non_slack_solved_generation[p_mw]",
        "test_receiving_terminal_public_validation[branch_p_mw-p_to_mw]",
        "test_receiving_terminal_public_validation[branch_q_mvar-q_to_mvar]",
    }
    for o in ("order0", "order1"):
        for bus in ("reference", "pv"):
            failures.add(f"test_competing_online_targets_keep_first_online_source[{o}-{bus}]")
    for position in ("True", "False"):
        for kind in ("trafo", "impedance"):
            failures.add(f"test_disabled_branch_agrees_with_its_removal[{position}-{kind}]")
    reports = {}
    for stage in ("stock", "candidate"):
        if stage == "candidate":
            for patch in patches[:3]:
                run(repo, "git", "apply", str(patch))
            run(repo, "git", "apply", "--exclude=test/*", str(patches[3]))
        xml = out / f"{stage}.xml"
        args = [sys.executable, "-m", "pytest", "--noconftest", "-q", "--tb=short", "--maxfail=0", "--junitxml", str(xml),
                "test/converter/test_public_converter.py", "test/converter/test_from_ppc_service_state.py"]
        process = subprocess.run(args, cwd=repo)
        tests = ET.parse(xml).findall(".//testcase")
        assert len(tests) == 22
        assert not any(t.find("error") is not None or t.find("skipped") is not None for t in tests)
        observed = {t.get("name") for t in tests if t.find("failure") is not None}
        assert observed == (failures if stage == "stock" else set()), observed
        assert process.returncode == (1 if stage == "stock" else 0)
        reports[stage] = {t.get("name"): ("failed" if t.get("name") in observed else "passed") for t in tests}
    (out / "receipt.json").write_text(json.dumps({"base": base, "tests": reports}, indent=2) + "\n")
    print("11 named baseline failures, 11 baseline controls, 22 candidate passes")


if __name__ == "__main__":
    main()
