"""Recompute hosted comparisons from sanitized native rows, optionally verifying the original ZIPs."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
CASES = ("pv_offline_first", "pv_online_first")
ENGINES = ("matpower", "pandapower")
FIELDS = {"bus": ("vm_pu", "va_deg"), "branch": ("p_from_mw", "q_from_mvar", "p_to_mw", "q_to_mvar"),
          "gen": ("p_mw", "q_mvar")}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def extract(archive):
    """Read an allowlist of numeric tables, model metadata and verifier outcomes."""
    with ZipFile(archive) as z:
        report = json.loads(z.read("report.json"))
        manifest = json.loads(z.read("manifest.json"))
        upload = report["upload"]
        output = {"artifact_sha256": sha(archive.read_bytes()), "upload_sha256": upload["sha256"],
                  "upload_bytes": upload["bytes"], "archive_filename": upload["filename"],
                  "upload_format": upload["format"], "profile": manifest["profile"],
                  "archive_generated_utc": manifest["generated"], "counts": report["cases"][0]["counts"],
                  "execution_harness_git_sha": report["provenance"]["harness_git_sha"],
                  "powerio": report["provenance"]["powerio"], "engines": {}}
        for engine in ENGINES:
            verification = json.loads(z.read(f"{engine}/verification.json"))
            summary = json.loads(z.read(f"{engine}/summary.json"))
            meta = next(s for s in report["solvers"] if s["name"] == engine)
            metrics = verification["verifier"]["metrics"]
            data = {"version": meta["version"], "status": verification["status"], "result": verification["result"],
                    "reference_check": verification["reference_check"], "reference_answer": verification["reference_answer"],
                    "termination": summary["termination"], "iterations": summary["iterations"],
                    "verifier_residual_pu": metrics["residual"]["max_pu"],
                    "verifier_branch_consistency_pu": metrics["branch_consistency"]["max_pu"]}
            for table, fields in FIELDS.items():
                raw = z.read(f"{engine}/{table}.csv").decode("utf-8")
                rows = list(csv.DictReader(io.StringIO(raw)))
                data[table] = {r[table]: {k: float(r[k]) for k in fields} for r in rows}
                if len(data[table]) != len(rows):
                    raise ValueError(f"Duplicate {table} identifiers")
            output["engines"][engine] = data
        return output


def compare(a, b):
    result = {}
    for table in ("bus", "branch"):
        if set(a[table]) != set(b[table]):
            raise ValueError(f"Unmatched {table} identifiers")
        for field in FIELDS[table]:
            result[field] = max(abs(a[table][i][field] - b[table][i][field]) for i in a[table])
    result["peak_terminal_mw_or_mvar"] = max(result[k] for k in FIELDS["branch"])
    return result


def measurements(data):
    cases = data["completed"]
    return {"row_order": {eng: compare(cases[CASES[0]]["engines"][eng], cases[CASES[1]]["engines"][eng])
                          for eng in ENGINES},
            "between_engines": {name: compare(cases[name]["engines"]["matpower"], cases[name]["engines"]["pandapower"])
                                for name in CASES}}


def verify(data, archive_dir=None):
    assert set(data["completed"]) == set(CASES)
    assert data["unmeasured"]["ref_offline_first"]["status"] == "quota_rejection_before_solve"
    assert data["unmeasured"]["ref_online_first"]["status"] == "not_submitted_after_quota_rejection"
    for name, record in data["completed"].items():
        if archive_dir:
            assert extract(archive_dir / (name + ".zip")) == record
            assert sha((archive_dir / (name + ".m")).read_bytes()) == record["upload_sha256"]
        assert record["upload_sha256"] == data["input_sha256"][name]
        assert record["counts"] == {"bus": 3, "branch": 3, "gen": 3} and record["profile"] == "pf-basic-v1"
        assert record["powerio"] == "0.12.5" and record["execution_harness_git_sha"] is None
        for eng, v in record["engines"].items():
            assert v["version"] == {"matpower": "8.1", "pandapower": "3.5.6"}[eng]
            assert v["result"] and v["status"] == "verified" and v["termination"] == "converged"
            assert v["reference_check"] is None and v["reference_answer"] is None
            for table in FIELDS:
                assert len(v[table]) == 3 and all(math.isfinite(val) for row in v[table].values() for val in row.values())
            offline = "bus-2-2" if name == CASES[0] else "bus-2-3"
            online = "bus-2-3" if name == CASES[0] else "bus-2-2"
            assert v["gen"][offline] == {"p_mw": 0.0, "q_mvar": 0.0}
            assert math.isclose(v["gen"][online]["p_mw"], 28.0)
    observed = measurements(data)
    assert observed == data["comparisons"]
    assert all(all(value == 0 for value in cols.values()) for cols in observed["row_order"].values())
    for cols in observed["between_engines"].values():
        assert cols["vm_pu"] == 0.0 and cols["va_deg"] < 1e-12 and cols["peak_terminal_mw_or_mvar"] < 1e-11
    print("Verified four hosted solver outputs, both row-order contrasts and both inter-solver comparisons; two REF inputs unmeasured.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="Optional directory of the two original ZIPs and the two submitted .m files")
    args = parser.parse_args()
    verify(json.loads((HERE / "ledger.json").read_bytes()), args.archives)
