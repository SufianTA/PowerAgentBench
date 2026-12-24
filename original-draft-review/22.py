"""Direct PyPSA LPF ranking and transfer of the published connectivity diagnostic."""
import json
import logging
from pathlib import Path

import numpy as np
from n2_contingency_search import steady_state_agentic as grid


def public_case(source):
    """Convert the published MATPOWER/PYPOWER DC data only, on its original MVA base."""
    c = source()
    bus, branch, gen = c["bus"], c["branch"], c["gen"]
    branch = branch[branch[:, 10] > 0]
    gen = gen[gen[:, 7] > 0]
    assert np.all(branch[:, 5] > 0) and np.all(branch[:, 9] == 0)
    idx = {int(r[0]): i for i, r in enumerate(bus)}
    return grid.GridCase(n_bus=len(bus), from_bus=np.array([idx[int(v)] for v in branch[:,0]]),
                         to_bus=np.array([idx[int(v)] for v in branch[:,1]]),
                         x=branch[:,3]*np.where(branch[:,8]==0,1,branch[:,8]), rating=branch[:,5],
                         load=bus[:,2].copy(), gen_buses=np.array([idx[int(g[0])] for g in gen]),
                         gen_p=gen[:,1], gen_min=gen[:,9], gen_max=gen[:,8], gen_cost=np.ones(len(gen)),
                         slack=int(np.where(bus[:,1]==3)[0][0]), name=source.__name__)


def top_bounds(oracle, candidates, selected, k=20):
    """Range of hits across every top-k set consistent with cutoff ties."""
    values = sorted((oracle[p] for p in candidates), reverse=True)
    k = min(k, len(values))
    if not k:
        return {"k":0,"minimum":None,"maximum":None}
    cutoff = values[k-1]
    tolerance = 1e-9
    strict = {p for p in candidates if oracle[p] > cutoff+tolerance}
    tied = {p for p in candidates if abs(oracle[p]-cutoff) <= tolerance}
    slots = k-len(strict)
    hits = len(strict & selected)
    return {"k":k,"strictly_above":len(strict),"boundary_size":len(tied),"cutoff":cutoff,
            "minimum":hits+max(0,slots-len(tied-selected)),
            "maximum":hits+min(slots,len(tied & selected))}


def transfer_study():
    from pypower.case30 import case30
    from pypower.case24_ieee_rts import case24_ieee_rts
    from n2_contingency_search.contingency_coverage import ConnectivityReport, screen_by_imbalance
    results = {}
    for source in (case30, case24_ieee_rts):
        case = public_case(source)
        candidates = grid.contingency_space(case)
        oracle = grid.evaluate_contingencies(case, candidates)
        report = ConnectivityReport(case, oracle, 20)
        arms = [screen_by_imbalance(case, candidates, 80, 20), grid.HybridToolAgent(80, 20).run(case, candidates)]
        arms_result = {}
        for arm in arms:
            row = report.score(arm)
            assert len(arm.validated) == 80 and len(arm.reported) == 20
            for group, targets in report.targets.items():
                row[group+"_top_reported_and_validated"] = len(targets & set(arm.reported) & set(arm.validated))
            row["global_reported_tie_bounds"]=top_bounds(oracle,set(oracle),set(arm.validated)&set(arm.reported))
            row["connected_validated_tie_bounds"]=top_bounds(oracle,report.groups["connected"],set(arm.validated))
            arms_result[arm.name] = row
        ranked = sorted(oracle.values(), reverse=True)
        results[source.__name__] = {"pairs":len(candidates), "rank20_severity":ranked[19], "rank21_severity":ranked[20],
                                    "tie_at_global_cutoff": abs(ranked[19]-ranked[20]) < 1e-9,"arms":arms_result}
    return results



if __name__ == "__main__":
    result = transfer_study()
    Path("result-22.json").write_text(json.dumps(result, indent=2)+"\n")
    print("MEASURED "+json.dumps(result))
