"""Replay one public benchmark family through the three contributor candidates together."""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandapower as pp
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pandapower.converter.pypower import from_ppc

def read(path):
    return json.loads(Path(path).read_text())

def save(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")

async def mcp_decisions(panel):
    decisions, measurements = {}, {}
    params = StdioServerParameters(command=sys.executable, args=["-m", "powermcp", "run", "pandapower"], env=dict(os.environ))
    with tempfile.TemporaryDirectory() as tmp:
        async with stdio_client(params) as (src, dst), ClientSession(src, dst) as session:
            await session.initialize()
            assert "assess_line_mva_after_outages" in {t.name for t in (await session.list_tools()).tools}
            async def call(name, args):
                result = await session.call_tool(name, args)
                assert not result.is_error, result.content
                return json.loads(result.content[0].text)
            for row in panel["cases"]:
                case = row["input"]
                ppc = {k: np.array(case[k], dtype=float) for k in ("bus", "branch", "gen")}
                ppc.update(version="2", baseMVA=case["baseMVA"])
                net = from_ppc(ppc, f_hz=60)
                lookup = net._from_ppc_lookups["branch"]
                def line_id(idx):
                    target = lookup.iloc[idx]
                    assert target.element_type == "line", target
                    label = int(target.element)
                    assert tuple(net.line.loc[label, ["from_bus", "to_bus"]]) == tuple(ppc["branch"][idx, :2])
                    return label
                args = dict(outage_line_ids=[line_id(i) for i in case["outage_rows"]],
                            monitor_line_id=line_id(case["monitor_row"]), limit_mva=case["limit_mva"])
                path = Path(tmp) / (row["id"] + ".json")
                pp.to_json(net, str(path))
                assert (await call("load_network", {"file_path": str(path)}))["status"] == "success"
                measured = await call("assess_line_mva_after_outages", args)
                assert measured["status"] == "success" and type(measured["overload"]) is bool, measured
                decisions[row["id"]] = "overload" if measured["overload"] else "clear"
                measurements[row["id"]] = measured["max_terminal_mva"]
    return decisions, measurements

def main():
    cli = Path("bench/benchmarks/steady/contingency_overload_decision/run_study.py").resolve()
    def run(*args):
        subprocess.run([sys.executable, str(cli), *args], check=True)
    run("prepare", "--holdout", "case30", "--split", "holdout", "--budget", "12",
        "--public", "inputs.json", "--key", "key.json", "--seed", "approval-public-case30")
    panel = read("inputs.json")
    decisions, measurements = asyncio.run(asyncio.wait_for(mcp_decisions(panel), timeout=300))
    save("tool-decisions.json", {"panel_id": panel["panel_id"], "decisions": decisions})
    run("score", "--key", "key.json", "--submission", "tool-decisions.json", "--output", "scores.json")
    key, metrics = read("key.json"), read("scores.json")["metrics"]
    gaps = {i:abs(value-key["truth"][i]["max_terminal_mva"]) for i,value in measurements.items()}
    assert metrics["correct"] == metrics["assessed_cases"] == len(gaps) == 12, metrics
    assert set(decisions.values()) == {"clear", "overload"}
    assert max(gaps.values()) < 1e-4, gaps
    receipt = dict(benchmark_cases=12, tool_solves=len(decisions), correct=metrics["correct"],
                   overloads=metrics["overloads"], clear=metrics["clear_cases"], max_gap_mva=max(gaps.values()),
                   correct_flip_pairs=metrics["correct_flip_pairs"], flip_pairs=metrics["flip_pairs"],
                   correct_order_pairs=metrics["correct_order_pairs"], order_pairs=metrics["order_pairs"])
    save("three-candidate-check.json", receipt)
    print("VERIFIED_CHAIN", json.dumps(receipt))

if __name__ == "__main__":
    main()
