"""Verify public run provenance and count witnesses on the pinned Texas snapshot."""
import json
from pathlib import Path
from check import ROOT
from replay_public import calculate


def main():
    pins = json.loads((ROOT / "conformance/texas/evidence.json").read_bytes())
    records = []
    for engine, expected, count in [("matpower", "accepted", 0), ("helmpy", "inconsistent", 32)]:
        report = calculate("ACTIVSg2000", engine, "qlim")
        key = engine + ".pf-qlim-v1"
        if report["source_sha256"] != pins["source_sha256"] or report["files_sha256"] != pins["datasets"][key]["file_sha256"]:
            raise RuntimeError(f"Public bytes changed since the pinned release: {key}")
        if (report["decision"], report.get("pv_violations")) != (expected, count):
            raise AssertionError(report)
        values = [r["control_distance_linf_pu"] for r in report["pv_checks"]]
        counts = {str(t): sum(d > t for d in values) for t in (1e-6, 1e-5, 1e-4, 1e-3, 1e-2)}
        record = {k: v for k, v in report.items() if k not in ("witnesses", "pv_checks")}
        record["counts_by_equal_pu_tolerance"] = counts
        record["largest_distance_pu"] = max(values, default=0)
        record["worst_pv"] = report["pv_checks"][0] if values else None
        records.append(record)
        Path(engine + "-pv-report.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print("PV_AUDIT_RECEIPT " + json.dumps(records, allow_nan=False))
    Path("pv-audit-summary.json").write_text(json.dumps(records, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
