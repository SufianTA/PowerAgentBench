"""Compare the source AC terminal readings to each import route before transport."""
import copy
import json
import numpy as np
import pandapower as pp
from pandapower.converter.pypower.from_ppc import from_ppc
from pypower.ppoption import ppoption
from pypower.runpf import runpf
from pypower.case24_ieee_rts import case24_ieee_rts

results = []
for pair in ((0,1),(3,4)):
    original = case24_ieee_rts()
    control = copy.deepcopy(original)
    control["branch"][list(pair),10] = 0
    source, solved = runpf(control, ppoption(VERBOSE=0,OUT_ALL=0,PF_TOL=1e-10))
    assert solved
    expected = source["branch"][9,13:17]
    for tap in ("hv","lv"):
        net = from_ppc(copy.deepcopy(original),f_hz=60,tap_side=tap)
        labels = net._from_ppc_lookups["branch"]
        def line(i):
            assert labels.element_type.iloc[i] == "line"
            return int(labels.element.iloc[i])
        net.line.loc[[line(i) for i in pair],"in_service"] = False
        pp.runpp(net,algorithm="nr",init="flat",calculate_voltage_angles=True,enforce_q_lims=False,
                 voltage_depend_loads=False,tolerance_mva=1e-8,numba=False,lightsim2grid=False)
        measured = net.res_line.loc[line(9),["p_from_mw","q_from_mvar","p_to_mw","q_to_mvar"]].values.astype(float)
        results.append({"outages":pair,"tap":tap,"expected":expected.tolist(),"measured":measured.tolist(),
                        "max_error":float(np.max(np.abs(measured-expected)))})
print(json.dumps({"package":pp.__file__,"results":results},indent=2))
