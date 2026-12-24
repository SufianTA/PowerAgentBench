"""Drive an installed PowerMCP pandapower server on the frozen benchmark exchange.

Generate the input with matpower_cases.py export in the benchmark environment.
In the PowerMCP environment run: python replay.py inputs.json --output results.json
"""
import argparse
import asyncio
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import numpy as np
import pandapower as pp
from pandapower.converter.pypower.from_ppc import from_ppc
from powermcp.registry import get_tool


FIELDS = ("p_from_mw", "q_from_mvar", "p_to_mw", "q_to_mvar")
PANEL_SHA256 = "853f5e365f224753cce9363b1e1a4382f69525096361cf324878cdc5a9dd0126"
TOLERANCE = 1e-4  # Absolute MW or MVAr, same threshold as the native MATPOWER exchange.


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


async def call(session, name, args):
    result = await session.call_tool(name, args)
    if result.is_error:
        raise RuntimeError("MCP tool call failed")
    return json.loads(result.content[0].text)


async def measure(session, record, directory):
    source = record["network_input"]
    expected = record["expected"]
    summary = {"id": record["id"], "network_input_sha256": digest(source),
               "source_outage_rows": source["outage_rows"], "source_monitor_row": source["monitor_row"],
               "limit_mva": source["limit_mva"], "expected_overload": record["overload"],
               "expected_terminals": {field: expected[field] for field in FIELDS}}
    ppc = {"version": "2", "baseMVA": source["baseMVA"]}
    ppc.update({key: np.asarray(source[key], dtype=float) for key in ("bus", "gen", "branch")})
    if np.any(ppc["bus"][:,9] <= 0):
        return {**summary, "status": "unavailable", "reason": "missing_source_nominal_bus_kv"}
    try:
        net = from_ppc(ppc, f_hz=60)
        branch_rows = [*source["outage_rows"], source["monitor_row"]]
        labels = net._from_ppc_lookups["branch"].loc[branch_rows]
        if not labels.element_type.eq("line").all():
            return {**summary, "status": "unavailable", "reason": "non_line_native_mapping",
                    "native_types": list(labels.element_type)}
        first, second, monitored = map(int, labels.element)
        native_ids = [first, second, monitored]
        for raw_id, native_id in zip(branch_rows, native_ids, strict=True):
            native_ends = list(net.line.loc[native_id, ["from_bus", "to_bus"]])
            if list(ppc["branch"][raw_id,:2]) != native_ends:
                return {**summary, "status": "unavailable", "reason": "direction_or_identity_mismatch"}
        path = directory / "case.json"
        pp.to_json(net, str(path))
        loaded = await call(session, "load_network", {"file_path": str(path)})
        if loaded["status"] != "success":
            return {**summary, "status": "failed", "reason": "load_failed"}
        result = await call(session, "assess_line_mva_after_outages", {
            "outage_line_ids": [first, second], "monitor_line_id": monitored, "limit_mva": source["limit_mva"]})
        if result["status"] != "success":
            return {**summary, "status": "unavailable", "reason": "native_tool_unavailable"}
        if (result["profile"] != "basic-ac-flat-nr" or result["outage_line_ids"] != [first, second]
                or result["monitor_line_id"] != monitored or result["limit_mva"] != source["limit_mva"]
                or type(result["overload"]) is not bool or any(not math.isfinite(result[k]) for k in FIELDS)):
            return {**summary, "status": "failed", "reason": "invalid_native_response"}
        measured = {field: result[field] for field in FIELDS}
        peak_error = max(abs(measured[k] - expected[k]) for k in FIELDS)
        peak_mva = max(math.hypot(measured["p_from_mw"], measured["q_from_mvar"]),
                       math.hypot(measured["p_to_mw"], measured["q_to_mvar"]))
        matched = (peak_mva > source["limit_mva"]) == result["overload"] == record["overload"]
        return {**summary, "status": "assessed", "profile": result["profile"], "native_ids": native_ids,
                "measured_terminals": measured, "measured_overload": result["overload"],
                "max_terminal_gap_mw_or_mvar": peak_error, "label_match": matched,
                "passes": matched and peak_error <= TOLERANCE}
    except Exception as exc:
        # Keep failed observations and avoid serializing local file paths/logs.
        return {**summary, "status": "failed", "reason": "conversion_or_rpc_failure",
                "exception_class": type(exc).__name__}


async def main(inputs, destination):
    raw = inputs.read_bytes()
    records = json.loads(raw)
    if digest([(item["id"], item["network_input"]) for item in records]) != PANEL_SHA256:
        raise ValueError("Expected the 48 frozen synthetic benchmark inputs in their original order")
    with TemporaryDirectory() as tmp:
        params = StdioServerParameters(command=sys.executable, args=["-m", "powermcp", "run", "pandapower"],
                                       env=dict(os.environ, POWERIO_MCP_ALLOWED_ROOTS=tmp))
        async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            names = {t.name for t in (await session.list_tools()).tools}
            if not {"load_network", "assess_line_mva_after_outages"}.issubset(names):
                raise ValueError("Required tools are missing from this server revision")
            rows = [await measure(session, record, Path(tmp)) for record in records]
    directory = get_tool("pandapower").resolve_server_dir()
    assessed = [row for row in rows if row["status"] == "assessed"]
    expected_coverage = all(row["status"] == "assessed" if row["id"].startswith(("case30-", "case118-"))
                            else row.get("reason") == "missing_source_nominal_bus_kv" for row in rows)
    result = {
        "exchange_sha256": sha256(raw).hexdigest(), "public_input_panel_sha256": PANEL_SHA256,
        "python": platform.python_version(), "operating_system": platform.system(),
        "versions": {k: version(k) for k in ("powermcp", "pandapower", "mcp", "powerio", "numpy", "scipy", "pandas")},
        "server_source_sha256": {p: sha256((directory/p).read_bytes()).hexdigest()
                                 for p in ("panda_mcp.py", "security_assessment.py")},
        "tolerance_mw_or_mvar": TOLERANCE, "counts": dict(Counter(row["status"] for row in rows)),
        "label_agreements": sum(row["label_match"] for row in assessed),
        "max_terminal_gap_mw_or_mvar": max((row["max_terminal_gap_mw_or_mvar"] for row in assessed), default=None),
        "pass": expected_coverage and all(row["passes"] for row in assessed), "rows": rows,
    }
    destination.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("counts", "label_agreements", "max_terminal_gap_mw_or_mvar", "pass")}))
    return result["pass"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(0 if asyncio.run(main(args.inputs, args.output)) else 1)
