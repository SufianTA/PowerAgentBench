"""Prespecified fictional sources. No AC or participant imports."""
import copy
import math
import random

import numpy as np


def cycle(n):
    return [(i, (i + 1) % n) for i in range(n)]


def mesh(rows, cols):
    return ([(r * cols + c, r * cols + c + 1) for r in range(rows) for c in range(cols - 1)]
            + [(r * cols + c, (r + 1) * cols + c) for r in range(rows - 1) for c in range(cols)])


def prism(n):
    return cycle(n) + [(a + n, b + n) for a, b in cycle(n)] + [(a, a + n) for a in range(n)]


FAMILIES = {
    "ladder6": ("development", 6, mesh(2, 3)),
    "wheel8": ("development", 8, cycle(7) + [(i, 7) for i in range(7)]),
    "chord10": ("development", 10, cycle(10) + [(0, 5), (2, 7), (4, 9), (1, 6)]),
    "chord7": ("holdout", 7, cycle(7) + [(0, 3), (2, 5), (3, 6)]),
    "cube8": ("holdout", 8, prism(4)),
    "mesh9": ("holdout", 9, mesh(3, 3)),
    "prism10": ("holdout", 10, prism(5)),
    "spoke11": ("holdout", 11, cycle(10) + [(i, 10) for i in (0, 2, 4, 7, 9)]),
    "mesh12": ("holdout", 12, mesh(3, 4) + [(1, 6), (5, 10)]),
    "chord13": ("holdout", 13, cycle(13) + [(0, 5), (2, 8), (3, 10), (6, 11), (4, 9)]),
}
ATTEMPTS = {"natural": 24, "stress": 16}
SEED = "internal-fictional-grid-design/01"
PLANNING_PF = 0.94


def dc_flow(branches, demand, nonref, share, outages=()):
    """MW per oriented branch, or None if the connectivity check fails."""
    n = len(demand)
    injection = -np.array(demand, dtype=float)
    scheduled = 0.67 * sum(demand)
    injection[nonref[0]] += scheduled * share
    injection[nonref[1]] += scheduled * (1 - share)
    injection[0] -= injection.sum()
    incidence = np.zeros((len(branches), n))
    inverse_x = np.zeros(len(branches))
    for i, (a, b, _, x, *_) in enumerate(branches):
        if i not in outages:
            incidence[i, int(a) - 1] = 1
            incidence[i, int(b) - 1] = -1
            inverse_x[i] = 1 / x
    if np.linalg.matrix_rank(incidence[:, 1:]) != n - 1:
        return None
    laplacian = incidence.T @ (inverse_x[:, None] * incidence)
    theta = np.zeros(n)
    theta[1:] = np.linalg.solve(laplacian[1:, 1:], injection[1:])
    return inverse_x * (incidence @ theta)


def source_family(name):
    _, n, edges = FAMILIES[name]
    rng = random.Random(f"{SEED}/source/{name}")
    demand = [round(rng.uniform(7, 16), 3) for _ in range(n)]
    q_fraction = [round(rng.uniform(.20, .38), 4) for _ in range(n)]
    nonref = rng.sample(range(1, n), 2)
    branches = []
    for a, b in edges:
        x = round(rng.uniform(.052, .14), 5)
        r = round(x * rng.uniform(.08, .17), 5)
        charging = round(rng.uniform(.004, .022), 5)
        branches.append([a + 1, b + 1, r, x, charging, 0, 0, 0, 0, 0, 1, -32, 32])
    planning = np.stack([abs(dc_flow(branches, demand, nonref, share))
                         for share in (.24, .5, .76)])
    for row, value in zip(branches, planning.max(axis=0), strict=True):
        rating = max(20, 10 * math.ceil(value / PLANNING_PF * 1.25 / 10))
        row[5:8] = [rating] * 3
    return demand, q_fraction, nonref, branches


def group(name, arm, index, source):
    nominal, q_fraction, nonref, branch_table = source
    branches = copy.deepcopy(branch_table)
    rng = random.Random(f"{SEED}/{arm}/{name}/{index}")
    scale = rng.uniform(.78, 1.08)
    demand = [round(p * scale * rng.uniform(.91, 1.09), 3) for p in nominal]
    shares = [rng.uniform(.19, .32), rng.uniform(.68, .81)]
    if rng.randrange(2):
        shares.reverse()
    trip1, trip2, monitor = rng.sample(range(len(branches)), 3)
    if arm == "stress":
        flow = [dc_flow(branches, demand, nonref, share, (trip1, trip2)) for share in shares]
        if all(v is not None for v in flow):
            midpoint = sum(abs(v[monitor]) for v in flow) / (2 * PLANNING_PF)
            rating = max(10, 5 * math.floor(midpoint / 5 + .5))
            branches[monitor][5:8] = [rating] * 3
    bus = []
    for j, p in enumerate(demand):
        bus_type = 3 if j == 0 else (2 if j in nonref else 1)
        bus.append([j + 1, bus_type, p, round(p * q_fraction[j], 3), 0, 0, 1, 1, 0,
                    115, 1, 1.07, .93])
    capacity = 5 * math.ceil(sum(nominal) * .95 / 5)
    q_limit = 5 * math.ceil(sum(nominal) * .55 / 5)

    def generators(share):
        scheduled = round(.67 * sum(demand), 4)
        first = round(scheduled * share, 4)
        powers = (0, first, round(scheduled - first, 4))
        return [[loc + 1, pg, 0, q_limit, -q_limit, 1.00, 100, 1, capacity, 0] + [0] * 11
                for loc, pg in zip([0, *nonref], powers, strict=True)]

    base = {"baseMVA": 100, "bus": bus, "branch": branches, "gen": generators(shares[0]),
            "outage_rows": [trip1, trip2], "monitor_row": monitor, "limit_mva": branches[monitor][5]}
    changed = {**base, "gen": generators(shares[1])}
    rotation = rng.randrange(1, 3)
    permuted = {**changed, "gen": changed["gen"][rotation:] + changed["gen"][:rotation]}
    return {"network": name, "base": base, "changed": changed, "permuted": permuted}
