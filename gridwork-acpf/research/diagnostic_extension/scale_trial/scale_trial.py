"""Run the released CLI in fresh processes against deterministic synthetic cases."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time
from zipfile import ZipFile

from radial_fixture import BASE, DELTA_MVAR, SOLVER, generate


RELEASE_SHA256 = "46ee57302bb9466caea05e6b2f20ab2ae2b5e6a5cf0a5651d0d307fddf1c5c8a"


def identify(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def hardware():
    info = {"platform": platform.platform(), "architecture": platform.machine(),
            "logical_processors_visible": os.cpu_count(), "processor": platform.processor(),
            "python": sys.version, "interpreter": platform.python_implementation(),
            "clock": time.get_clock_info("perf_counter").implementation}
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        import winreg
        for field, key, value in [
            ("cpu_model", r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString"),
            ("system_manufacturer", r"HARDWARE\DESCRIPTION\System\BIOS", "SystemManufacturer"),
            ("system_product", r"HARDWARE\DESCRIPTION\System\BIOS", "SystemProductName"),
        ]:
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as handle:
                    info[field] = winreg.QueryValueEx(handle, value)[0].strip()
            except OSError:
                pass
        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
                (key, ctypes.c_ulonglong) for key in
                ("total_phys", "avail_phys", "total_page", "avail_page", "total_virt", "avail_virt", "extended")]
        memory = MemoryStatus()
        memory.length = ctypes.sizeof(memory)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
            info["visible_physical_memory_bytes"] = memory.total_phys
    return info


def validate(receipt, case, variant, code):
    inputs = case["files"]
    review = receipt["solvers"][SOLVER]["source_review"]
    errors = []
    def check(condition, description):
        if not condition:
            errors.append(description)
    check(receipt["bridge_status"] == "reviewed", "bridge status")
    check(receipt["binding"] == "upload_sha256_and_case_sha256_matched", "binding")
    check(receipt["source_counts"] == case["counts"], "source counts")
    check(receipt["source_sha256"] == inputs[case["source"]]["sha256"], "source digest")
    check(receipt["archive_sha256"] == inputs[variant + ".zip"]["sha256"], "archive digest")
    check(receipt["tolerance"] == 1e-6, "default tolerance")
    check(all(v <= 1e-6 for k, v in review["max_residuals"].items()
              if k != "reported_terminal_powers_pu" or variant == "clean"), "unmodified checks")
    if variant == "clean":
        check(code == 0 and review["decision"] == "accepted", "clean decision / exit")
    else:
        check(code == 2 and review["decision"] == "inconsistent", "changed decision / exit")
        check(review["failing_checks"] == ["reported_terminal_powers_pu"], "failing checks")
        witness = review["witness"]
        check(witness["location"] == case["changed_location"] and
              witness["source_buses"] == case["source_buses"], "terminal location / endpoints")
        check(witness["quantity"] == "terminal_Q" and witness["unit"] == "MVAr", "quantity / unit")
        for key, expected in [("absolute_residual", DELTA_MVAR), ("normalized_residual", DELTA_MVAR / BASE),
                              ("expected", case["expected_terminal_q_mvar"]),
                              ("observed", case["changed_terminal_q_mvar"])]:
            check(math.isclose(witness[key], expected, abs_tol=1e-10, rel_tol=0), "witness " + key)
    return errors


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release_zip", type=Path)
    parser.add_argument("new_output_dir", type=Path)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("repeats must be positive")
    release = identify(args.release_zip)
    if release["sha256"] != RELEASE_SHA256:
        parser.error("release archive does not match the trial's pinned SHA-256")

    output = args.new_output_dir.resolve()
    output.mkdir()
    kit = output / "release"
    with ZipFile(args.release_zip) as archive:
        archive.extractall(kit)  # Only after matching the exact release bytes above.
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}
    started = datetime.now(timezone.utc).isoformat()
    result = {"schema": "powerarena-synthetic-radial-scale/v1", "started_utc": started,
              "release": release, "host": hardware(), "cases": {}, "attempts": [], "receipts": {},
              "child_environment": {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"},
              "timing": "perf_counter_ns before subprocess.run to return, fresh process, receipt file output",
              "repeats_per_variant": args.repeats}
    sizes = [32, 256, 2048]
    for n in sizes:
        case_dir = output / str(n)
        case = generate(case_dir, n)
        case["files"] = {p.name: identify(p) for p in sorted(case_dir.iterdir())}
        result["cases"][str(n)] = case

    for repeat in range(args.repeats):
        order = sizes[repeat % len(sizes):] + sizes[:repeat % len(sizes)]
        variants = ("clean", "changed") if repeat % 2 == 0 else ("changed", "clean")
        for n in order:
            case_dir = output / str(n)
            case = result["cases"][str(n)]
            for variant in variants:
                relative = f"{n}/{variant}-{repeat + 1}.json"
                receipt_path = output / relative
                cmd = [sys.executable, str(kit / "review-export.py"), str(case_dir / (variant + ".zip")),
                       str(case_dir / case["source"]), "--output", str(receipt_path)]
                record = {"buses": n, "variant": variant, "repeat": repeat + 1}
                start_ns = time.perf_counter_ns()
                try:
                    run = subprocess.run(cmd, cwd=kit, env=env, capture_output=True, timeout=120)
                    record.update(wall_ns=time.perf_counter_ns() - start_ns, exit_code=run.returncode)
                    for field in ("stdout", "stderr"):
                        data = getattr(run, field)
                        if data:
                            record[field] = data.decode("utf-8", errors="replace")
                    receipt = json.loads(receipt_path.read_bytes())
                    digest = identify(receipt_path)["sha256"]
                    result["receipts"][digest] = receipt
                    record["receipt_sha256"] = digest
                    record["errors"] = validate(receipt, case, variant, run.returncode)
                except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
                    record.setdefault("wall_ns", time.perf_counter_ns() - start_ns)
                    record["errors"] = [type(exc).__name__ + ": " + str(exc)]
                result["attempts"].append(record)
                save_json(output / "measurements.json", result)
    summary = {}
    for n in sizes:
        summary[str(n)] = {}
        for variant in ("clean", "changed"):
            group = [r for r in result["attempts"] if r["buses"] == n and r["variant"] == variant]
            timing = [r["wall_ns"] for r in group]
            summary[str(n)][variant] = {"min_ns": min(timing), "median_ns": statistics.median(timing),
                                        "max_ns": max(timing), "errors": sum(bool(r["errors"]) for r in group)}
    result["summary"] = summary
    result["completed_utc"] = datetime.now(timezone.utc).isoformat()
    result["all_matched_oracle"] = all(not r["errors"] for r in result["attempts"])
    save_json(output / "measurements.json", result)
    print(json.dumps(summary, indent=2))
    return 0 if result["all_matched_oracle"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
