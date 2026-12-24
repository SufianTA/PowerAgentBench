"""Direct PyPSA LPF ranking and transfer of the published connectivity diagnostic."""
import json
import logging
from pathlib import Path

import networkx as nx
import numpy as np
import pypsa
from n2_contingency_search import steady_state_agentic as grid


def ranking(values):
    # Deterministic ties at 1e-9 of dimensionless overload.
    return sorted(values, key=lambda pair: (-round(values[pair], 9), pair))


def branch_study():
    raw = grid.make_n2_case("case39-control", 1000)
    model = grid.make_n2_case("case39-lpf", 1000)
    np.testing.assert_array_equal(raw.base_injection, model.base_injection)
    np.testing.assert_array_equal(raw.rating, model.rating)
    network = pypsa.Network(grid.DEFAULT_CASE39_NETWORK_FILE)
    network.generators.p_set = 0.0
    network.loads.p_set = 0.0
    network.add("Load", ["probe-" + name for name in model.bus_names],
                bus=model.bus_names, p_set=-model.base_injection)
    graph = nx.MultiGraph()
    graph.add_nodes_from(range(model.n_bus))
    for i, (a, b) in enumerate(zip(model.from_bus, model.to_bus)):
        graph.add_edge(a, b, key=i)
    values = {k: {} for k in ("raw", "effective", "reference")}
    max_error = 0.0
    for pair in grid.contingency_space(model):
        after = graph.copy()
        for i in pair:
            after.remove_edge(model.from_bus[i], model.to_bus[i], key=i)
        if not nx.is_connected(after):
            continue
        trial = network.copy()
        for i in pair:
            kind, name = model.branch_names[i].split(":", 1)
            trial.remove(kind.title(), name)
        trial.lpf()
        np.testing.assert_allclose(trial.buses_t.p.iloc[0].reindex(model.bus_names), model.base_injection, atol=1e-7, rtol=0)
        flow = np.r_[trial.lines_t.p0.iloc[0], trial.transformers_t.p0.iloc[0]]
        remain = np.ones(model.n_line, dtype=bool)
        remain[list(pair)] = False
        ref = float(np.maximum(abs(flow) / model.rating[remain] - 1.1, 0).sum())
        values["reference"][pair] = ref
        eff = grid.dc_power_flow(model, pair)
        values["raw"][pair] = grid.dc_power_flow(raw, pair).severity
        values["effective"][pair] = eff.severity
        max_error = max(max_error, float(np.max(abs(flow - eff.flows[remain]))))
    ranks = {k: ranking(v) for k, v in values.items()}
    targets = set(ranks["reference"][:20])
    worst = max(targets, key=lambda p: abs(ranks["raw"].index(p)-ranks["reference"].index(p)))
    verdict = {key: len(targets.intersection(rank[:20])) for key, rank in ranks.items()}
    assert verdict["effective"] == 20 and max_error < 1e-6
    return {"case": "case39", "dispatch_seed": 1000, "connected_pairs": len(ranks["raw"]),
            "top20_overlap": verdict, "max_effective_flow_error_mw": max_error,
            "top20_missing_from_raw": [{"source_branch_rows":p, "reference_rank":ranks["reference"].index(p)+1,
                                         "raw_rank":ranks["raw"].index(p)+1} for p in ranks["reference"][:20] if p not in ranks["raw"][:20]],
            "top20_added_by_raw": [{"source_branch_rows":p, "reference_rank":ranks["reference"].index(p)+1,
                                    "raw_rank":ranks["raw"].index(p)+1} for p in ranks["raw"][:20] if p not in targets],
            "reference_rank20_severity": values["reference"][ranks["reference"][19]],
            "reference_rank21_severity": values["reference"][ranks["reference"][20]],
            "top20_largest_raw_rank_displacement": {"source_branch_rows": worst,
                    "raw_rank": ranks["raw"].index(worst)+1, "reference_rank": ranks["reference"].index(worst)+1}}



if __name__ == "__main__":
    logging.disable(logging.WARNING)
    result = branch_study()
    Path("result-20.json").write_text(json.dumps(result, indent=2)+"\n")
    print("MEASURED "+json.dumps(result))
