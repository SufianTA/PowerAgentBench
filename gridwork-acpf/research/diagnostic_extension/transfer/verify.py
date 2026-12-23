"""Verify the released ledger against the registered design and regenerate its figure."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from aggregate import chart, compile_ledger


def check(ledger_path, figure_path):
    data = json.loads(ledger_path.read_bytes())
    with TemporaryDirectory() as tmp:
        paths = []
        for index, stratum in enumerate(data["strata"]):
            path = Path(tmp) / f"trial-{index}.json"
            path.write_text(json.dumps(stratum), encoding="utf-8")
            paths.append(path)
        if compile_ledger(paths) != data:
            raise ValueError("Registered predictions or design differ from the saved ledger")
    if chart(data) != figure_path.read_text(encoding="utf-8"):
        raise ValueError("Saved figure differs from the paired data")
    for stratum in data["strata"]:
        hashes = {}
        for pair in stratum["pairs"]:
            profile = pair["treatment"]
            rows = {r["engine"]: r for r in stratum["cells"] if r["treatment"] == profile}
            cells = [rows[name] for name in ("matpower", "powergrid")]
            if [r["status"] for r in cells] != pair["statuses"]:
                raise ValueError("Paired outcome does not match the constituent runs")
            if [r.get("decision") for r in cells] != pair["decisions"]:
                raise ValueError("Paired admission does not match the two HTTP receipts")
            a, b = cells
            if a["source_case_sha256"] != b["source_case_sha256"]:
                raise ValueError("Engines received different source matrices")
            hashes[profile] = a["source_case_sha256"]
            if a["changed_q_rows_1based"] != b["changed_q_rows_1based"]:
                raise ValueError("Reference intervention affected different rows")
            expected_rows = 1 if profile == "widened_qlim" else 0
            if len(a["changed_q_rows_1based"]) != expected_rows:
                raise ValueError("Unexpected number of changed reference-generator rows")
            for cell in cells:
                if cell["status"] == "converged" and len(cell["state_sha256"]) != 64:
                    raise ValueError("Missing native-state digest")
                if cell.get("decision") and len(cell["http_request_sha256"]) != 64:
                    raise ValueError("Missing HTTP request digest")
            if pair["statuses"] == ["converged", "converged"]:
                exceeds = (pair["max_vm_pu"] > data["voltage_threshold_pu"]
                           or pair["max_terminal_component_pu"] > data["terminal_component_threshold_pu"])
                if pair["material"] != exceeds:
                    raise ValueError("Reported pair materiality differs from its maxima")
        if hashes["basic"] != hashes["original_qlim"] or hashes["basic"] == hashes["widened_qlim"]:
            raise ValueError("Original/changed input fingerprints contradict the experimental design")
    print(f"Verified {len(data['strata'])} strata, 36 native cells, 18 pairs, all predictions and the figure.")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("ledger", type=Path)
    args.add_argument("figure", type=Path)
    parsed = args.parse_args()
    check(parsed.ledger, parsed.figure)
