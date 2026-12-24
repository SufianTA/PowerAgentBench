"""Public IEEE RTS-24 double-outage checks against source RATE_A values and PYPOWER."""
import asyncio
import copy
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandapower as pp
from pandapower.converter.pypower.from_ppc import from_ppc
from pypower.api import ppoption, runpf
from pypower.case24_ieee_rts import case24_ieee_rts
from pypower.case30 import case30

from steady_line_comparison import compare_revisions
from steady_line_comparison.__main__ import stdio_revision


async def main(before, after, case_name):
    positive_control = case_name == "case30"
    ppc = case30() if positive_control else case24_ieee_rts()
    net = from_ppc(copy.deepcopy(ppc), f_hz=60)
    lookup = net._from_ppc_lookups["branch"]
    def native(idx):
        row = lookup.iloc[idx]
        assert row.element_type == "line"
        label = int(row.element)
        assert tuple(net.line.loc[label, ["from_bus","to_bus"]]) == tuple(ppc["branch"][idx,:2])
        return label
    monitor = 28 if positive_control else 9
    limit = float(ppc["branch"][monitor, 5])
    assert (limit, set(ppc["bus"][:,9])) == ((32.,{135.}) if positive_control else (175.,{138.,230.}))
    receipts = []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "rts.json"
        pp.to_json(net, str(path))
        source = path.read_bytes()
        panel = [((0,7),False),((3,4),True)] if positive_control else [((0,1),False),((3,4),True)]
        for pair, expected in panel:
            outage = copy.deepcopy(ppc)
            outage["branch"][list(pair),10] = 0
            solution, ok = runpf(outage, ppoption(VERBOSE=0, OUT_ALL=0, PF_TOL=1e-10))
            assert ok == 1
            terminals = solution["branch"][monitor,13:17]
            apparent = max(math.hypot(*terminals[:2]), math.hypot(*terminals[2:]))
            assert (apparent > limit) == expected
            report = await compare_revisions(source, [native(i) for i in pair], native(monitor), limit,
                stdio_revision("earlier-working", sys.executable, before, 100),
                stdio_revision("candidate", sys.executable, after, 100))
            for side in ("before","after"):
                got = report[side]["measurement"]
                assert got["status"] == "assessed", report
                observed = [got[n] for n in ("p_from_mw","q_from_mvar","p_to_mw","q_to_mvar")]
                if positive_control:
                    assert got["overload"] is expected, got
                    np.testing.assert_allclose(observed, terminals, rtol=0, atol=1e-4)
            native_net = copy.deepcopy(net)
            native_net.line.loc[[native(i) for i in pair],"in_service"] = False
            pp.runpp(native_net,algorithm="nr",init="flat",calculate_voltage_angles=True,
                     enforce_q_lims=False,voltage_depend_loads=False,tolerance_mva=1e-8,
                     lightsim2grid=False,numba=False)
            native_pq = native_net.res_line.loc[native(monitor),
                     ["p_from_mw","q_from_mvar","p_to_mw","q_to_mvar"]].values.astype(float)
            np.testing.assert_allclose(observed,native_pq,rtol=0,atol=1e-5)
            assert report["comparison"]["classification"] == "agreement"
            receipts.append({"source_outage_rows":pair,"monitor_row":monitor,"rating_mva":limit,
                             "pypower_reference":terminals.tolist(),"reference_mva":apparent,
                             "source_overload":expected,"mcp_overload":got["overload"],
                             "max_source_terminal_gap":float(np.max(np.abs(observed-terminals))),
                             "max_native_terminal_gap":float(np.max(np.abs(observed-native_pq))),"report":report})
        bus = pp.create_bus(net, vn_kv=138, in_service=False)
        pp.create_ext_grid(net, bus)
        pp.to_json(net, str(path))
        delta = await compare_revisions(path.read_bytes(), [native(i) for i in (3,4)], native(monitor), limit,
            stdio_revision("earlier-working", sys.executable, before, 100),
            stdio_revision("candidate", sys.executable, after, 100))
        assert delta["before"]["measurement"]["status"] == "unavailable", delta
        assert delta["after"]["measurement"]["overload"] == receipts[1]["mcp_overload"], delta
        original_value = receipts[1]["report"]["after"]["measurement"]["max_terminal_mva"]
        assert abs(delta["after"]["measurement"]["max_terminal_mva"] - original_value) < 1e-4
        print("offline spare slack", delta["before"]["measurement"]["status"], delta["after"]["measurement"]["max_terminal_mva"])
        Path(f"{case_name}-offline-source.json").write_text(json.dumps(delta,indent=2))
    Path(f"{case_name}-receipt.json").write_text(json.dumps(receipts,indent=2))
    for r in receipts:
        print({k:v for k,v in r.items() if k != "report"})


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1],sys.argv[2],sys.argv[3]))
