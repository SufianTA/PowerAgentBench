"""Generate an exact AC solution on a synthetic binary tree and two export ZIPs."""
import csv
import hashlib
import io
import json
from zipfile import ZipFile, ZipInfo, ZIP_STORED


BASE = 100
DELTA_MVAR = 2.5
SOLVER = "analytic-tree"
PROFILE = "pf-basic-v1"
UNITS = {
    "vm_pu": "per unit", "va_deg": "degrees", "p_mw": "MW", "q_mvar": "Mvar",
    "p_from_mw": "MW", "p_to_mw": "MW", "q_from_mvar": "Mvar", "q_to_mvar": "Mvar",
}


def csv_bytes(rows):
    buffer = io.StringIO(newline="")
    csv.writer(buffer, lineterminator="\n").writerows(rows)
    return buffer.getvalue().encode("ascii")


def write_zip(path, members):
    with ZipFile(path, "x") as archive:
        for name, data in sorted(members.items()):
            entry = ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0))
            entry.compress_type = ZIP_STORED
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            if isinstance(data, dict):
                data = json.dumps(data, sort_keys=True, separators=(",", ":")).encode("ascii")
            archive.writestr(entry, data)


def generate(directory, size):
    if size < 2 or size > 65536 or size & (size - 1):
        raise ValueError("size must be a power of two from 2 through 65536")
    directory.mkdir()
    leaves = [0] * (size + 2)
    for bus in range(size, 0, -1):
        children = range(2 * bus, min(size, 2 * bus + 1) + 1)
        leaves[bus] = sum(leaves[c] for c in children) or 1

    volt = [1.0] * (size + 1)
    buses, branches, terminal = [], [], []
    branch_header = ["branch", "p_from_mw", "q_from_mvar", "p_to_mw", "q_to_mvar"]
    for child in range(2, size + 1):
        parent = child // 2
        current = leaves[child] / size  # I = current * (1-j) pu
        volt[child] = volt[parent] - current / 16  # z = (1+j)/32 pu
        sending = BASE * volt[parent] * current
        receiving = -BASE * volt[child] * current
        terminal.append([f"{parent}-{child}", sending, sending, receiving, receiving])
        branches.append(f"{parent} {child} .03125 .03125 0 100 100 100 0 0 1 -360 360;")
    for bus in range(1, size + 1):
        # Internal buses have zero demand by current conservation.
        demand = BASE * volt[bus] / size if 2 * bus > size else 0
        buses.append(f"{bus} {3 if bus == 1 else 1} {demand} {demand} 0 0 1 1 0 110 1 1.05 .90;")
    gross = BASE * leaves[1] / size
    case = f"radial{size}"
    source = ("\n".join([
        f"function mpc = {case}", "mpc.version = '2';", f"mpc.baseMVA = {BASE};",
        "mpc.bus = [", *buses, "];", "mpc.gen = [",
        f"1 {gross} {gross} 100 -100 1 100 1 100 0;", "];", "mpc.branch = [", *branches, "];",
    ]) + "\n").encode("ascii")
    filename = case + ".m"
    (directory / filename).write_bytes(source)
    digest = hashlib.sha256(source).hexdigest()
    counts = {"bus": size, "gen": 1, "branch": size - 1}
    outcome = {"result": True, "status": "verified", "termination": "converged"}
    files = ["bus.csv", "gen.csv", "branch.csv", "summary.json", "verification.json"]
    manifest = {"case": filename, "profile": PROFILE, "units": UNITS,
                "solvers": {SOLVER: {**outcome, "files": files}}}
    run_id = f"synthetic-{case}"
    report = {
        "arena_results": 1,
        "upload": {"format": "matpower", "sha256": digest, "bytes": len(source), "filename": filename},
        "provenance": {"powerio": "0.12.5"},
        "cases": [{"title": filename, "key": case, "source_sha256": digest, "counts": counts,
                   "bus_kinds_restated": {"pv_to_pq": 0, "pq_to_pv": 0}}],
        "profiles": [{"name": PROFILE, "analysis": "acpf"}],
        "runs": [{"solver": SOLVER, "case": case, "profile": PROFILE, "analysis": "acpf",
                  "run_id": run_id, "termination": "converged", "status": "verified"}],
    }
    members = {
        "manifest.json": manifest, "report.json": report,
        SOLVER + "/summary.json": {"analysis": "acpf", "contract": 1, "run_id": run_id, "termination": "converged"},
        SOLVER + "/verification.json": outcome,
        SOLVER + "/bus.csv": csv_bytes([["bus", "vm_pu", "va_deg"]] + [[i, volt[i], 0] for i in range(1, size + 1)]),
        SOLVER + "/gen.csv": csv_bytes([["gen", "p_mw", "q_mvar"], ["bus-1", gross, gross]]),
    }
    branch_path = SOLVER + "/branch.csv"
    members[branch_path] = csv_bytes([branch_header] + terminal)
    write_zip(directory / "clean.zip", members)
    expected = terminal[-1][-1]
    terminal[-1][-1] += DELTA_MVAR
    members[branch_path] = csv_bytes([branch_header] + terminal)
    write_zip(directory / "changed.zip", members)
    return {"source": filename, "counts": counts, "expected_terminal_q_mvar": expected,
            "changed_terminal_q_mvar": terminal[-1][-1], "source_buses": [size // 2, size],
            "changed_location": f"branch:{size - 1}:to"}
