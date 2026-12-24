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

from steady_line_comparison import compare_revisions
from steady_line_comparison.__main__ import stdio_revision


async def main(before, after):
    ppc = case24_ieee_rts()
    net = from_ppc(copy.deepcopy(ppc), f_hz=60)
    lookup = net._from_ppc_lookups["branch"]
    def native(idx):
        row = lookup.iloc[idx]
        assert row.element_type == "line"
        label = int(row.element)
        assert tuple(net.line.loc[label, ["from_bus","to_bus"]]) == tuple(ppc["branch"][idx,:2])
        return label
    monitor = 9
    limit = float(ppc["branch"][monitor, 5])
    assert limit == 175 and set(ppc["bus"][:,9]) == {138.,230.}
    receipts = []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "rts.json"
        pp.to_json(net, str(path))
        source = path.read_bytes()
        for pair, expected in [((0,1),False), ((3,4),True)]:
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
                assert got["overload"] is expected, got
                observed = [got[n] for n in ("p_from_mw","q_from_mvar","p_to_mw","q_to_mvar")]
                np.testing.assert_allclose(observed, terminals, rtol=0, atol=1e-4)
            assert report["comparison"]["classification"] == "agreement"
            receipts.append({"source_outage_rows":pair,"monitor_row":monitor,"rating_mva":limit,
                             "pypower_reference":terminals.tolist(),"reference_mva":apparent,
                             "overload":expected,"report":report})
        bus = pp.create_bus(net, vn_kv=138, in_service=False)
        pp.create_ext_grid(net, bus)
        pp.to_json(net, str(path))
        delta = await compare_revisions(path.read_bytes(), [native(i) for i in (3,4)], native(monitor), limit,
            stdio_revision("earlier-working", sys.executable, before, 100),
            stdio_revision("candidate", sys.executable, after, 100))
        assert delta["before"]["measurement"]["status"] == "unavailable", delta
        assert delta["after"]["measurement"]["overload"] is True, delta
        assert abs(delta["after"]["measurement"]["max_terminal_mva"] - receipts[1]["reference_mva"]) < 1e-4
        print("offline spare slack", delta["before"]["measurement"]["status"], delta["after"]["measurement"]["max_terminal_mva"])
        Path("rts-offline-source.json").write_text(json.dumps(delta,indent=2))
    Path("rts-receipt.json").write_text(json.dumps(receipts,indent=2))
    for r in receipts:
        print({k:v for k,v in r.items() if k != "report"})


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1],sys.argv[2]))
