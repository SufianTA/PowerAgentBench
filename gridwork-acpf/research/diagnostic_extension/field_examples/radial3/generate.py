"""Generate two synthetic PowerArena-format exports using a three-bus AC line model."""

import argparse
import cmath
import csv
import hashlib
import io
import json
import math
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo


BASE_MVA = 50
VOLTAGE = {81: 1.02 + 0j, 24: 0.999 - 0.025j, 57: 0.986 - 0.039j}
# Source bus, destination bus, series impedance (pu), and total line charging (pu).
LINES = [(81, 24, 0.02 + 0.04j, 0.018), (24, 57, 0.025 + 0.05j, 0.0125)]
PROFILE = "pf-basic-v1"
SOLVER = "rectangular-reference"
UNITS = {
    "vm_pu": "per unit", "va_deg": "degrees", "p_mw": "MW", "q_mvar": "Mvar",
    "p_from_mw": "MW", "q_from_mvar": "Mvar", "p_to_mw": "MW", "q_to_mvar": "Mvar",
}


def number(value):
    return format(value, ".12f").rstrip("0").rstrip(".")


def circuit_powers():
    injection = dict.fromkeys(VOLTAGE, 0j)
    terminals = {}
    for start, end, impedance, charging in LINES:
        v_start, v_end = VOLTAGE[start], VOLTAGE[end]
        series_current = (v_start - v_end) / impedance
        shunt_admittance = 0.5j * charging
        i_start = series_current + v_start * shunt_admittance
        i_end = -series_current + v_end * shunt_admittance
        s_start = BASE_MVA * v_start * i_start.conjugate()
        s_end = BASE_MVA * v_end * i_end.conjugate()
        terminals[start, end] = s_start, s_end
        injection[start] += s_start
        injection[end] += s_end
    return injection, terminals


def source_bytes(injection):
    lines = ["function mpc = radial3", "mpc.version = '2';", f"mpc.baseMVA = {BASE_MVA};", "mpc.bus = ["]
    lines.append("81 3 0 0 0 0 1 1.02 0 110 1 1.1 .9;")
    for bus in (24, 57):
        demand = -injection[bus]
        lines.append(f"{bus} 1 {number(demand.real)} {number(demand.imag)} 0 0 1 1 0 110 1 1.1 .9;")
    gen = injection[81]
    lines.extend(["];", "mpc.gen = [",
                  f"81 {number(gen.real)} {number(gen.imag)} 50 -50 1.02 50 1 80 0;",
                  "];", "mpc.branch = ["])
    for start, end, impedance, charging in LINES:
        lines.append(f"{start} {end} {number(impedance.real)} {number(impedance.imag)} "
                     f"{number(charging)} 60 60 60 0 0 1 -360 360;")
    return ("\n".join(lines + ["];", "end", ""])).encode("ascii")


def csv_bytes(rows):
    output = io.StringIO(newline="")
    csv.writer(output, lineterminator="\n").writerows(rows)
    return output.getvalue().encode("ascii")


def json_bytes(record):
    return (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("ascii")


def archive_members(source, injection, terminals):
    digest = hashlib.sha256(source).hexdigest()
    case, filename, run_id = "radial3", "radial3.m", "radial3-constructed-reference"
    verdict = {"result": True, "status": "verified", "termination": "converged"}
    files = ["branch.csv", "bus.csv", "gen.csv", "summary.json", "verification.json"]
    manifest = {"case": filename, "profile": PROFILE, "units": UNITS,
                "solvers": {SOLVER: {**verdict, "files": files}}}
    report = {
        "arena_results": 1,
        "upload": {"format": "matpower", "sha256": digest, "bytes": len(source), "filename": filename},
        "provenance": {"powerio": "0.12.5"},
        "cases": [{"title": filename, "key": case, "source_sha256": digest,
                   "counts": {"bus": 3, "gen": 1, "branch": 2},
                   "bus_kinds_restated": {"pv_to_pq": 0, "pq_to_pv": 0}}],
        "profiles": [{"name": PROFILE, "analysis": "acpf"}],
        "runs": [{"solver": SOLVER, "case": case, "profile": PROFILE, "analysis": "acpf",
                  "run_id": run_id, "termination": "converged", "status": "verified"}],
    }
    summary = {"analysis": "acpf", "contract": 1, "run_id": run_id, "termination": "converged"}
    gen = injection[81]
    buses = [["bus", "vm_pu", "va_deg"]]
    for bus in (57, 81, 24):
        voltage = VOLTAGE[bus]
        buses.append([bus, number(abs(voltage)), number(math.degrees(cmath.phase(voltage)))])
    branches = [["branch", "p_from_mw", "q_from_mvar", "p_to_mw", "q_to_mvar"]]
    for (start, end), (s_from, s_to) in reversed(terminals.items()):
        branches.append([f"{start}-{end}", number(s_from.real), number(s_from.imag),
                         number(s_to.real), number(s_to.imag)])
    common = {
        "manifest.json": json_bytes(manifest), "report.json": json_bytes(report),
        f"{SOLVER}/summary.json": json_bytes(summary),
        f"{SOLVER}/verification.json": json_bytes(verdict),
        f"{SOLVER}/bus.csv": csv_bytes(buses),
        f"{SOLVER}/gen.csv": csv_bytes([["gen", "p_mw", "q_mvar"],
                                         ["bus-81", number(gen.real), number(gen.imag)]]),
    }
    key = f"{SOLVER}/branch.csv"
    clean = {**common, key: csv_bytes(branches)}
    for row in branches[1:]:
        if row[0] == "24-57":
            row[4] = number(float(row[4]) + 1.75)
    changed = {**common, key: csv_bytes(branches)}
    return clean, changed


def write_zip(path, members):
    # Fixed timestamps, permissions, ordering and storage make both archives reproducible.
    with ZipFile(path, "x") as archive:
        for name, data in sorted(members.items()):
            info = ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_STORED)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_directory", type=Path)
    directory = parser.parse_args().new_directory
    directory.mkdir()
    injection, terminals = circuit_powers()
    source = source_bytes(injection)
    clean, changed = archive_members(source, injection, terminals)
    (directory / "radial3.m").write_bytes(source)
    write_zip(directory / "clean.zip", clean)
    write_zip(directory / "changed.zip", changed)


if __name__ == "__main__":
    main()
