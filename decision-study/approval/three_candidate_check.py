"""Replay one public benchmark family through the three contributor candidates together."""
import asyncio
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

def read(path):
    return json.loads(Path(path).read_text())

def save(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")

async def mcp_decisions(panel):
    import pandapower as pp
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from pandapower.converter.pypower import from_ppc
    decisions, measurements = {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        params = StdioServerParameters(command=sys.executable, args=["-m", "powermcp", "run", "pandapower"],
                                       cwd=tmp, env={"POWERIO_MCP_ALLOWED_ROOTS": tmp})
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
                loaded = await call("load_network", {"file_path": str(path)})
                assert loaded["status"] == "success", loaded
                measured = await call("assess_line_mva_after_outages", args)
                assert measured["status"] == "success" and type(measured["overload"]) is bool, measured
                decisions[row["id"]] = "overload" if measured["overload"] else "clear"
                measurements[row["id"]] = measured["max_terminal_mva"]
    return decisions, measurements

def benchmark(*args):
    cli = Path("bench/benchmarks/steady/contingency_overload_decision/run_study.py").resolve()
    subprocess.run([sys.executable, str(cli), *args], check=True)

def prepare():
    from pypower.api import ppoption, runpf
    benchmark("prepare", "--holdout", "case30", "--split", "holdout", "--budget", "12",
              "--public", "inputs.json", "--key", "key.json", "--seed", "approval-public-case30")
    refs = {}
    for row in read("inputs.json")["cases"]:
        case = row["input"]
        ppc = {t:np.array(case[t], dtype=float) for t in ("bus", "branch", "gen")}
        ppc.update(version="2", baseMVA=case["baseMVA"])
        solved, ok = runpf(ppc, ppoption(VERBOSE=0, OUT_ALL=0, PF_TOL=1e-10))
        assert ok == 1
        refs[row["id"]] = {t:solved[t].tolist() for t in ("bus", "branch", "gen")}
    save("intact-reference.json", refs)

def validate_transfer():
    import pandapower as pp
    from pandapower.converter.pypower import from_ppc, validate_from_ppc
    refs = read("intact-reference.json")
    panel = read("inputs.json")
    for row in panel["cases"]:
        ref = {k:np.array(a, dtype=float) for k,a in refs[row["id"]].items()}
        ref.update(version="2", baseMVA=row["input"]["baseMVA"])
        net = from_ppc(ref, f_hz=60)
        pp.runpp(net, trafo_model="pi", init="flat", calculate_voltage_angles=True,
                 tolerance_mva=1e-10, enforce_q_lims=False, numba=False)
        limits = dict(branch_p_mw=1e-3, branch_q_mvar=1e-3, bus_vm_pu=None,
                      bus_va_degree=None, gen_p_mw=None, gen_q_mvar=None)
        assert validate_from_ppc(ref, net, limits), row["id"]
        idx = net.line.index[0]
        original = net.res_line.at[idx, "p_to_mw"]
        limits["branch_p_mw"] = 1.0
        net.res_line.at[idx, "p_to_mw"] = original + 0.5
        assert validate_from_ppc(ref, net, limits), row["id"]
        net.res_line.at[idx, "p_to_mw"] = original + 2.0
        assert not validate_from_ppc(ref, net, limits), row["id"]
        net.res_line.at[idx, "p_to_mw"] = original
    save("validated-inputs.json", panel)

def run_tool():
    panel = read("validated-inputs.json")
    decisions, measurements = asyncio.run(asyncio.wait_for(mcp_decisions(panel), timeout=300))
    save("tool-decisions.json", {"panel_id": panel["panel_id"], "decisions": decisions})
    save("tool-measurements.json", measurements)

def score():
    decisions = read("tool-decisions.json")["decisions"]
    measurements = read("tool-measurements.json")
    benchmark("score", "--key", "key.json", "--submission", "tool-decisions.json", "--output", "scores.json")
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
    {"prepare":prepare, "validate":validate_transfer, "tool":run_tool, "score":score}[sys.argv[1]]()
