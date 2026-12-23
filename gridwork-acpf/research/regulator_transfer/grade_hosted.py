"""Compare a downloaded PowerArena custom-run ZIP with the two registered IEEE 57 policies."""
import argparse
import csv
import hashlib
import io
import itertools
import json
from pathlib import Path
import re
import zipfile

import numpy as np
from experiment import arm, describe, solve

FIXTURE_SHA256 = "b74c2ab310bea7c0402bf43c82e831e0c90eebb139d62d915433dce07e2cfb01"


def load_fixture(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != FIXTURE_SHA256:
        raise ValueError("Expected the registered literal IEEE 57 half-range input")
    source = data.decode("utf-8")
    case = {"version": "2", "baseMVA": float(re.search(r"mpc.baseMVA\s*=\s*([\d.]+)", source)[1])}
    for name in ("bus", "gen", "branch"):
        block = re.search(r"mpc\." + name + r"\s*=\s*\[(.*?)\]", source, re.S)[1]
        case[name] = [[float(x) for x in row.split()] for row in block.split(";") if row.strip()]
    return case


def compare(zip_path, fixture_path):
    case = load_fixture(fixture_path)
    basic = solve(case, enforce_q_limits=False, tolerance=1e-9, max_iterations=50)
    if not basic.get("converged"):
        raise ValueError("The fixture's basic AC solve did not converge")
    expected = {}
    for name, release in (("freeze_only", False), ("release_aware", True)):
        ledger, state = arm(case, basic, describe(case)[0], release)
        if state is None:
            raise ValueError("The registered control policy failed: " + ledger["status"])
        expected[name] = state["vm_pu"]
    labels = basic["bus_ids"]
    engines, voltages, pairwise = {}, {}, {}
    with zipfile.ZipFile(zip_path) as archive:
        if archive.testzip() is not None:
            raise ValueError("Invalid result ZIP")
        report = json.loads(archive.read("report.json"))
        manifest = json.loads(archive.read("manifest.json"))
        if manifest["profile"] != "pf-qlim-v1" or report["upload"]["sha256"] != FIXTURE_SHA256:
            raise ValueError("The archive has a different profile or source upload")
        if len(report["cases"]) != 1 or any(report["cases"][0]["bus_kinds_restated"].values()):
            raise ValueError("Hosted bus types differ from the registered case")
        files = set(archive.namelist())
        for path in sorted(files):
            match = re.fullmatch(r"([a-zA-Z0-9_-]+)/verification\.json", path)
            if not match:
                continue
            engine = match[1]
            result = json.loads(archive.read(path))
            engines[engine] = {"status": result["status"], "termination": result["termination"],
                               "has_commercial_reference": result.get("reference_check") is not None}
            bus_file = engine + "/bus.csv"
            if bus_file not in files:
                continue
            rows = list(csv.DictReader(io.StringIO(archive.read(bus_file).decode())))
            by_bus = {int(r["bus"]): float(r["vm_pu"]) for r in rows}
            if len(rows) != len(by_bus) or set(by_bus) != set(labels):
                raise ValueError("Bus identities differ for " + engine)
            vm = np.asarray([by_bus[i] for i in labels])
            if not np.isfinite(vm).all() or np.any(vm <= 0):
                raise ValueError("Invalid voltage at " + engine)
            voltages[engine] = vm
            engines[engine]["max_vm_gap_to_policy_pu"] = {
                k: float(max(abs(vm - v))) for k, v in expected.items()}
    if len(voltages) < 2:
        raise ValueError("The archive does not contain a comparable pair of bus tables")
    for a, b in itertools.combinations(voltages, 2):
        gap = abs(voltages[a] - voltages[b])
        pairwise[a + " vs " + b] = {"max_vm_gap_pu": float(gap.max()), "bus": labels[int(gap.argmax())],
                                     "buses_above_1e-4": int(np.sum(gap > 1e-4))}
    return {"fixture_sha256": FIXTURE_SHA256, "engines": engines, "pairwise": pairwise}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("--fixture", type=Path, default=Path(__file__).parent / "fixtures" / "case57_qhalf.m")
    args = p.parse_args()
    print(json.dumps(compare(args.archive, args.fixture), indent=2, allow_nan=False))
