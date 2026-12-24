"""Positive control for the comparator; the seeded fork is never a proposed fix."""
import asyncio
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile

import numpy as np
import pandapower as pp
from pandapower.converter.pypower.from_ppc import from_ppc
from pypower.case24_ieee_rts import case24_ieee_rts
from steady_line_comparison import compare_revisions
from steady_line_comparison.__main__ import stdio_revision


async def main():
    ppc = case24_ieee_rts()
    net = from_ppc(ppc, f_hz=60)
    lookup = net._from_ppc_lookups["branch"]
    source_rows = [3, 4, 9]
    ids = [int(lookup.element.iloc[i]) for i in source_rows]
    assert all(lookup.element_type.iloc[i] == "line" for i in source_rows)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "source.json"
        pp.to_json(net, str(path))
        source = path.read_bytes()
    fields = ["p_from_mw","q_from_mvar","p_to_mw","q_to_mvar"]
    controls = []
    for seeded in (True, False):
        work = copy.deepcopy(net)
        work.line.loc[ids[:2],"in_service"] = False
        if seeded:
            work.line.at[ids[2],"c_nf_per_km"] = 0
        pp.runpp(work, algorithm="nr", init="flat", calculate_voltage_angles=True,
                 enforce_q_lims=False, voltage_depend_loads=False, numba=False,
                 lightsim2grid=False, tolerance_mva=1e-8)
        controls.append(work.res_line.loc[ids[2],fields].values.astype(float))
    maxima = [max(math.hypot(*x[:2]), math.hypot(*x[2:])) for x in controls]
    assert abs(maxima[0]-maxima[1]) > 1
    out = {"input_sha256":hashlib.sha256(source).hexdigest(),"checked_native_mva":maxima,
           "seed":"silently omit the monitored line charging only in the privately solved copy",
           "source_capacitance_nf_per_km":float(net.line.at[ids[2],"c_nf_per_km"]),"reports":{}}
    for name, limit in (("source_RATE_A",float(ppc["branch"][9,5])),("artificial_midpoint",sum(maxima)/2)):
        report = await compare_revisions(source,ids[:2],ids[2],limit,
            stdio_revision("intentional-fault",sys.executable,sys.argv[1],100),
            stdio_revision("candidate",sys.executable,sys.argv[2],100))
        for side, ref in zip(("before","after"),controls,strict=True):
            assert report[side]["source_sha256"] == out["input_sha256"]
            reading = report[side]["measurement"]
            assert reading["status"] == "assessed", report
            np.testing.assert_allclose([reading[f] for f in fields],ref,rtol=0,atol=1e-5)
        cls = report["comparison"]["classification"]
        assert cls == ("verdict_flip" if (maxima[0]>limit)!=(maxima[1]>limit) else "same_verdict_changed_powers")
        print(name,limit,maxima,cls,"source",out["input_sha256"])
        out["reports"][name] = report
    assert out["reports"]["artificial_midpoint"]["comparison"]["classification"] == "verdict_flip"
    Path("seeded-receipt.json").write_text(json.dumps(out,indent=2))


if __name__ == "__main__":
    asyncio.run(main())
