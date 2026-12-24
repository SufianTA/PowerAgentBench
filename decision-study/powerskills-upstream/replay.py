"""Execute the thermal playbook's actual example through a real MCP stdio client."""
import argparse
import asyncio
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


CASE = "powerskills-tool/skills/pandapower/case39.json"
GUIDE = "powerskills-engineering/skills/thermal-overload-mitigation/SKILL.md"
HASH = "d0a93aa67f251e5d2eced1a60935b8afdeea6c5be0367256ad88aee6b334a5e9"
TOOL = "assess_line_mva_after_outages"


async def run(root):
    guide = (root / GUIDE).read_text(encoding="utf-8")
    args, = [data for block in re.findall(r"```json\s+(.+?)\s*```", guide, re.S)
             if "outage_line_ids" in (data := json.loads(block))]
    filename = root / CASE
    if hashlib.sha256(filename.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != HASH:
        raise ValueError("The tracked public example differs from the registered fixture")
    params = StdioServerParameters(command=sys.executable, args=["-m", "powermcp", "run", "pandapower"],
                                   cwd=str(root), env=dict(os.environ))
    async with stdio_client(params) as (read, write), ClientSession(read, write) as client:
        await client.initialize()
        tools = {item.name for item in (await client.list_tools()).tools}
        required = {"load_network", "get_network_info", "run_power_flow", TOOL}
        if not required.issubset(tools):
            raise RuntimeError("Installed MCP is missing " + ", ".join(sorted(required - tools)))

        async def call(name, payload):
            result = await client.call_tool(name, payload)
            if result.is_error:
                raise RuntimeError(f"{name}: {result.content[0].text}")
            return json.loads(result.content[0].text)

        empty = await call(TOOL, args)
        assert empty["status"] == "unavailable" and empty["overload"] is None
        assert (await call("load_network", {"file_path": str(filename)}))["status"] == "success"
        assert (await call("run_power_flow", {}))["status"] == "success"
        info = (await call("get_network_info", {}))["info"]["line_data"]
        monitor = str(args["monitor_line_id"])
        assert [info["from_bus"][monitor], info["to_bus"][monitor]] == [2, 3]
        assert all(info["in_service"][str(i)] for i in [*args["outage_line_ids"], args["monitor_line_id"]])
        results = []
        for rating, expected in [(args["limit_mva"], True), (65.0, False)]:
            row = await call(TOOL, dict(args, limit_mva=rating))
            assert row["status"] == "success" and row["profile"] == "basic-ac-flat-nr"
            assert row["overload"] is expected and (row["from_bus"], row["to_bus"]) == (2, 3)
            ends = [math.hypot(row[f"p_{end}_mw"], row[f"q_{end}_mvar"]) for end in ("from", "to")]
            assert all(abs(a - b) < .02 for a, b in zip(ends, [45.78, 59.40], strict=True))
            assert abs(row["max_terminal_mva"] - max(ends)) < 1e-8
            assert abs(row["margin_mva"] - (rating - max(ends))) < 1e-8
            results.append(row)
        assert results[0]["max_terminal_mva"] == results[1]["max_terminal_mva"]
        return {"fixture_sha256_lf": HASH, "empty_network": {"status": empty["status"], "overload": None},
                "native_line": args["monitor_line_id"], "cases": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("powerskills", type=Path)
    parser.add_argument("receipt", type=Path)
    cli = parser.parse_args()
    result = asyncio.run(asyncio.wait_for(run(cli.powerskills.resolve()), timeout=120))
    with cli.receipt.open("x", encoding="utf-8") as file:
        json.dump(result, file, allow_nan=False, indent=2)
        file.write("\n")
