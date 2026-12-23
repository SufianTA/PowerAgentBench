"""Run the two registered case59 reporting controls, keeping original-source admission."""
import json
import math
import tempfile
from pathlib import Path

import run_panel as trial


def q_reports(folder):
    tables = json.loads((folder / "case59-tap_only-tables.json").read_bytes())
    report = {}
    for name in ("res_gen", "res_ext_grid", "res_bus"):
        table = tables[name]
        col = table["columns"].index("q_mvar")
        finite = []
        missing = []
        for idx, row in zip(table["index"], table["data"], strict=True):
            (finite if row[col] is not None and math.isfinite(row[col]) else missing).append(idx)
        report[name] = {"total": len(table["data"]), "finite": len(finite), "missing_native_indices": missing}
    return report


def main():
    root = trial.OUT
    source = json.loads((root / "case59-source.json").read_bytes())
    groups = trial.strata(source)
    primary = json.loads((root / "case59-tap_only-state.json").read_bytes())
    expected_hash = trial.sha(trial.encoded(source))
    ledger = {"source_sha256": expected_hash, "primary_q": q_reports(root), "cells": []}
    with tempfile.TemporaryDirectory() as tmp, trial.running_server(Path(tmp) / "audit.sqlite") as port:
        for control in ("bounded_q", "bounded_pmax"):
            trial.OUT = root / "bound_controls" / control
            trial.OUT.mkdir(parents=True, exist_ok=True)
            row = {"control": control, "case": "case59", "arm": "tap_only"}
            try:
                state = trial.measure("case59", source, groups, "tap_only", row, port, diagnostic_bounds=control)
                row["comparison"] = trial.between(source, groups, primary, state)
                row["native_q"] = q_reports(trial.OUT)
            except Exception as exc:
                row.update(status=row.get("stage", "control") + "_error", reason=f"{type(exc).__name__}: {exc}")
            if trial.sha(trial.encoded(source)) != expected_hash:
                raise RuntimeError("The untouched original source was mutated")
            ledger["cells"].append(row)
            print("BOUND_CELL", control, row["status"], row.get("decision"), row.get("native_q"))
    trial.save(root / "bound_controls" / "summary.json", ledger)


if __name__ == "__main__":
    main()
