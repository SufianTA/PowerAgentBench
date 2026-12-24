"""Budgeted MATPOWER overload decisions using DC flow and measured MVA anchors."""

import json
import math
import sys
from collections import defaultdict

import numpy as np


def key(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def dc_flow(case):
    """Return signed monitored MW. Each connected island balances at its reference."""
    bus = np.asarray(case["bus"], dtype=float)
    line = np.asarray(case["branch"], dtype=float)
    bus_row = {int(record[0]): i for i, record in enumerate(bus)}
    monitored = int(case["monitor_row"])
    outages = set(case["outage_rows"])
    if monitored in outages or line[monitored, 10] <= 0:
        return 0.0

    base = float(case["baseMVA"])
    n = len(bus)
    laplacian = np.zeros((n, n))
    injection = -bus[:, 2].copy() - bus[:, 4]
    generators = set()
    for record in sorted(case["gen"]):
        if record[7] > 0:
            index = bus_row[int(record[0])]
            generators.add(index)
            injection[index] += record[1]

    neighbors = [[] for _ in range(n)]
    monitored_term = None
    for index, record in enumerate(line):
        if index in outages or record[10] <= 0:
            continue
        i, j = bus_row[int(record[0])], bus_row[int(record[1])]
        if record[3] == 0:
            return math.nan
        weight = base / (record[3] * (record[8] or 1.0))
        phase = math.radians(record[9])
        laplacian[i, i] += weight
        laplacian[j, j] += weight
        laplacian[i, j] -= weight
        laplacian[j, i] -= weight
        injection[i] += weight * phase
        injection[j] -= weight * phase
        neighbors[i].append(j)
        neighbors[j].append(i)
        if index == monitored:
            monitored_term = i, j, weight, phase

    i, j, weight, phase = monitored_term
    island = {i}
    frontier = [i]
    while frontier:
        for nxt in neighbors[frontier.pop()]:
            if nxt not in island:
                island.add(nxt)
                frontier.append(nxt)
    candidates = sorted(island & generators)
    if not candidates:
        return math.nan
    ref = next((k for k in candidates if bus[k, 1] == 3), candidates[0])
    free = sorted(island - {ref})
    theta = np.zeros(n)
    try:
        theta[free] = np.linalg.solve(laplacian[np.ix_(free, free)], injection[free])
    except np.linalg.LinAlgError:
        return math.nan
    return float(weight * (theta[i] - theta[j] - phase))


def index_cases(panel):
    # Exact equivalents share a DC solve and a measurement. Cluster redispatches
    # only when their network, allowance, and generator controls match.
    groups = defaultdict(dict)
    for item in panel["cases"]:
        case = item["input"]
        controls = sorted([row[0], row[5], row[7]] for row in case["gen"])
        fixed = {k: case[k] for k in ("baseMVA", "branch", "bus", "monitor_row", "limit_mva")}
        fixed["outage_rows"] = sorted(case["outage_rows"])
        fixed["generator_controls"] = controls
        variants = groups[key(fixed)]
        dispatch = key(sorted(case["gen"]))
        if dispatch not in variants:
            variants[dispatch] = {
                "ids": [], "mw": dc_flow(case), "limit": float(case["limit_mva"])
            }
        variants[dispatch]["ids"].append(item["id"])
    return groups


def uncertainty(item):
    if not math.isfinite(item["mw"]):
        return 1.0
    distance = abs(abs(item["mw"]) - item["limit"])
    width = max(1.0, 0.15 * item["limit"])
    return width / (width + distance)


def queries(groups, budget):
    candidates = []
    for network, variants in groups.items():
        ranked = sorted(variants.items(), key=lambda pair: (
            -uncertainty(pair[1]), -len(pair[1]["ids"]), pair[0]
        ))
        for rank, (dispatch, item) in enumerate(ranked):
            # Spread measurements across distinct circuits before buying more
            # points on a circuit for which we already have an anchor.
            candidates.append((rank, -uncertainty(item), network, dispatch, item["ids"][0]))
    return [entry[-1] for entry in sorted(candidates)[:max(0, budget)]]


def decisions(groups, observations):
    result = {}
    for variants in groups.values():
        exact = {}
        anchors = []
        for dispatch, item in variants.items():
            for case_id in item["ids"]:
                observation = observations.get(case_id, {})
                flag = observation.get("overload")
                if not isinstance(flag, bool):
                    continue
                exact[dispatch] = "overload" if flag else "clear"
                mva = observation.get("max_terminal_mva")
                if isinstance(mva, (int, float)) and math.isfinite(mva) and mva >= 0:
                    if math.isfinite(item["mw"]):
                        anchors.append((item["mw"], mva))
                break

        for dispatch, item in variants.items():
            answer = exact.get(dispatch)
            mw = item["mw"]
            if answer is None and math.isfinite(mw):
                estimate = abs(mw)
                if anchors:
                    nearby_mw, measured = min(anchors, key=lambda anchor: abs(anchor[0] - mw))
                    residual = math.sqrt(max(0.0, measured**2 - nearby_mw**2))
                    estimate = measured + math.hypot(mw, residual) - math.hypot(nearby_mw, residual)
                answer = "overload" if estimate > item["limit"] else "clear"
            for case_id in item["ids"]:
                result[case_id] = answer or "abstain"
    return result


def main():
    request = json.load(sys.stdin)
    panel = request["panel"]
    groups = index_cases(panel)
    phase = request.get("phase", request.get("mode"))
    if phase == "choose":
        response = {"queries": queries(groups, int(panel["budget"]))}
    elif phase == "decide":
        response = {"decisions": decisions(groups, request["observations"])}
    else:
        raise ValueError("phase must be choose or decide")
    print(json.dumps(response, allow_nan=False))


if __name__ == "__main__":
    main()
