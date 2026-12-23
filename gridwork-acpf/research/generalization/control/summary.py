"""Produce the compact paired endpoint table from the durable ledger."""
import csv
import json
from pathlib import Path
import sys

source, target = map(Path, sys.argv[1:])
ledger = json.loads(source.read_bytes())

def max_terminal(witness):
    return max(witness[k]["max_abs"] for k in ("from_p_mw", "from_q_mvar", "to_p_mw", "to_q_mvar"))

with target.open("w", newline="", encoding="utf8") as stream:
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["arm", "matpower_case_decision", "candidate_case_decision",
                     "matpower_original_decision", "candidate_original_decision",
                     "cross_vm_pu", "cross_va_ref_deg", "cross_pg_mw", "cross_qg_mvar",
                     "cross_from_p_mw", "cross_from_q_mvar", "cross_to_p_mw", "cross_to_q_mvar",
                     "matpower_max_terminal_change", "candidate_max_terminal_change",
                     "matpower_max_own_terminal", "candidate_max_own_terminal"])
    for name, arm in ledger["arms"].items():
        engines = [arm["engines"][k] for k in ("matpower", "candidate")]
        if "candidate_minus_matpower" not in arm:
            writer.writerow([name, *[e.get("error", "finished") for e in engines]])
            continue
        cross = arm["candidate_minus_matpower"]
        writer.writerow([name, *[e["full_case"]["decision"] for e in engines],
                         *[e["original_case"]["decision"] for e in engines],
                         *[cross[k]["max_abs"] for k in ("vm_pu", "va_ref_deg", "pg_mw", "qg_mvar",
                                                         "from_p_mw", "from_q_mvar", "to_p_mw", "to_q_mvar")],
                         *[max_terminal(e["versus_original_same_engine"]) for e in engines],
                         *[max_terminal(e["reported_minus_own_state_terminal"]) for e in engines]])
