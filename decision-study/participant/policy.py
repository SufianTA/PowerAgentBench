"""Blind one-batch policy for post-contingency branch loading.

The estimator solves the affine P/Q balance once at the supplied bus state.
It never updates the balance equations or runs a nonlinear power flow.
"""

import cmath
import hashlib
import json
import math
import sys


def electrical_key(case):
    # A generator permutation is immaterial when online controllers at a bus
    # agree on their voltage. Preserve input order in ambiguous cases.
    voltage_sets = {}
    for row in case['gen']:
        if row[7] > 0:
            voltage_sets.setdefault(row[0], set()).add(row[5])
    generators = case['gen']
    if all(len(values) <= 1 for values in voltage_sets.values()):
        generators = sorted(generators)
    descriptor = [case['baseMVA'], case['bus'], generators, case['branch'],
                  sorted(case['outage_rows']), case['monitor_row']]
    compact = json.dumps(descriptor, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(compact.encode()).hexdigest()


def elimination_order(graph):
    # Eliminate low-degree buses first to keep the stdlib-only solve sparse.
    adjacent = {bus: set(neighbors) for bus, neighbors in graph.items()}
    order = []
    while adjacent:
        bus = min(adjacent, key=lambda k: (len(adjacent[k]), k))
        neighbors = adjacent.pop(bus)
        order.append(bus)
        for neighbor in neighbors:
            adjacent[neighbor].discard(bus)
            adjacent[neighbor].update(neighbors - {neighbor})
    return order


def solve_linear(rows, rhs):
    size = len(rhs)
    by_column = [set() for _ in rhs]
    for row_id, row in enumerate(rows):
        for column in row:
            by_column[column].add(row_id)
    pivots = []
    for col in range(size):
        candidates = by_column[col]
        if not candidates:
            raise ArithmeticError('singular balance')
        pivot = max(sorted(candidates), key=lambda r: abs(rows[r][col]))
        pivot_row = rows[pivot]
        diagonal = pivot_row[col]
        if abs(diagonal) < 1e-11:
            raise ArithmeticError('singular balance')
        pivots.append(pivot)
        for key in pivot_row:
            by_column[key].discard(pivot)
        for target in list(candidates):
            row = rows[target]
            factor = row.pop(col) / diagonal
            for key, value in pivot_row.items():
                if key == col:
                    continue
                updated = row.get(key, 0.) - factor * value
                if abs(updated) > 1e-15:
                    row[key] = updated
                    by_column[key].add(target)
                elif key in row:
                    del row[key]
                    by_column[key].discard(target)
            rhs[target] -= factor * rhs[pivot]
        candidates.clear()
    solution = [0.] * size
    for col in reversed(range(size)):
        pivot = pivots[col]
        row = rows[pivot]
        tail = sum(v * solution[k] for k, v in row.items() if k != col)
        solution[col] = (rhs[pivot] - tail) / row[col]
    return solution


def estimate(case):
    base = case['baseMVA']
    buses = {r[0]: r for r in case['bus'] if r[1] != 4}
    graph = {i: set() for i in buses}
    ybus = {i: {i: complex(r[4], r[5]) / base} for i, r in buses.items()}
    monitor = None
    trips = set(case['outage_rows'])
    for k, branch in enumerate(case['branch']):
        f, t, r, x, b = branch[:5]
        if k in trips or branch[10] <= 0 or f not in buses or t not in buses:
            continue
        tap = cmath.rect(branch[8] or 1., math.radians(branch[9]))
        series = 1 / complex(r, x)
        ytt = series + 0.5j * b
        yff, yft, ytf = ytt / abs(tap)**2, -series / tap.conjugate(), -series / tap
        for i, j, value in ((f, f, yff), (f, t, yft), (t, f, ytf), (t, t, ytt)):
            ybus[i][j] = ybus[i].get(j, 0j) + value
        if f != t:
            graph[f].add(t)
            graph[t].add(f)
        if k == case['monitor_row']:
            monitor = f, t, yff, yft, ytf, ytt
    if monitor is None:
        raise ValueError('monitor out of service')

    # The monitored flow depends only on its connected component.
    component = {monitor[0]}
    queue = list(component)
    while queue:
        i = queue.pop()
        for j in graph[i] - component:
            component.add(j)
            queue.append(j)
    gen_at = {i: [] for i in component}
    for g in case['gen']:
        if g[0] in component and g[7] > 0:
            gen_at[g[0]].append(g)
    refs = {i for i in component if buses[i][1] == 3 and gen_at[i]}
    pvs = {i for i in component if buses[i][1] == 2 and gen_at[i]}
    if not refs:
        # Allocation of island imbalance needs a reference choice.
        raise ValueError('missing reference')
    pq = component - refs - pvs
    voltage = {}
    for i in component:
        vm = gen_at[i][-1][5] if i in refs | pvs else buses[i][7]
        voltage[i] = cmath.rect(vm, math.radians(buses[i][8]))

    keys = []
    for i in elimination_order({i: graph[i] for i in component}):
        if i not in refs:
            keys.append((i, 'angle'))
        if i in pq:
            keys.append((i, 'vm'))
    indices = {key: n for n, key in enumerate(keys)}
    rows = [{} for _ in keys]
    rhs = [0.] * len(keys)
    for i in component - refs:
        bus = buses[i]
        target = (complex(math.fsum(g[1] for g in gen_at[i]) - bus[2],
                          math.fsum(g[2] for g in gen_at[i]) - bus[3]) / base)
        terms = {j: voltage[i] * (y * voltage[j]).conjugate()
                 for j, y in ybus[i].items()}
        anchor = sum(terms.values())
        p_index = indices[i, 'angle']
        q_index = indices.get((i, 'vm'))
        rhs[p_index] = (target - anchor).real
        if q_index is not None:
            rhs[q_index] = (target - anchor).imag
        for j, term in terms.items():
            local = anchor if j == i else 0j
            for kind, coefficient in [('angle', 1j * (local - term)), ('vm', local + term)]:
                col = indices.get((j, kind))
                if col is None:
                    continue
                if coefficient.real:
                    rows[p_index][col] = coefficient.real
                if q_index is not None and coefficient.imag:
                    rows[q_index][col] = coefficient.imag
    values = solve_linear(rows, rhs)
    da = {i: 0. for i in component}
    dv = da.copy()
    for (i, kind), change in zip(keys, values):
        (da if kind == 'angle' else dv)[i] = change
    max_angle = max((abs(da[i] - da[j]) for i in component for j in graph[i]), default=0.)
    max_vm = max(map(abs, dv.values()))
    f, t, yff, yft, ytf, ytt = monitor

    def terminal(i, j, self_y, other_y):
        local = voltage[i] * (self_y * voltage[i]).conjugate()
        other = voltage[i] * (other_y * voltage[j]).conjugate()
        change = 2 * local * dv[i] + other * (dv[i] + dv[j] + 1j * (da[i] - da[j]))
        return abs(local + other + change) * base

    mva = max(terminal(f, t, yff, yft), terminal(t, f, ytt, ytf))
    if not all(map(math.isfinite, (mva, max_angle, max_vm))):
        raise ArithmeticError('nonfinite estimate')
    uncertainty = (.002 * base + max(mva, .02 * base) *
                   (.009 + .30 * min(max_angle, 1.) + .90 * min(max_vm, .5)))
    return mva, uncertainty


def group_cases(panel):
    groups = {}
    for case in panel['cases']:
        groups.setdefault(electrical_key(case['input']), []).append(case)
    return groups


def approximate(group):
    try:
        return estimate(group[0]['input'])
    except (ArithmeticError, ValueError, KeyError, IndexError):
        return None


def choose(groups, budget):
    ranking = []
    for key, group in groups.items():
        fit = approximate(group)
        if fit is None:
            gain = .50 * len(group)
        else:
            mva, uncertainty = fit
            gain = sum(.5 / (1. + (abs(mva - c['input']['limit_mva']) / uncertainty)**2)
                       for c in group)
        representative = min((c['id'] for c in group), key=str)
        ranking.append((-gain, key, representative))
    ranking.sort()
    return {'queries': [row[-1] for row in ranking[:max(0, int(budget))]]}


def decide(groups, observations):
    output = {}
    for group in groups.values():
        replies = [observations[str(c['id'])] for c in group if str(c['id']) in observations]
        readings = [r['max_terminal_mva'] for r in replies if r['status'] == 'ok']
        fit = None if replies else approximate(group)
        for case in group:
            limit = case['input']['limit_mva']
            if readings:
                decision = 'overload' if readings[0] > limit else 'clear'
            elif fit is None:
                decision = 'abstain'
            else:
                mva, uncertainty = fit
                decision = 'overload' if mva > limit else 'clear'
                if abs(mva - limit) < .65 * uncertainty:
                    decision = 'abstain'
            output[case['id']] = decision
    return {'decisions': output}


def run(payload):
    groups = group_cases(payload['panel'])
    if payload['phase'] == 'choose':
        return choose(groups, payload['panel']['budget'])
    if payload['phase'] == 'decide':
        return decide(groups, payload['observations'])
    raise ValueError('unknown phase')


if __name__ == '__main__':
    json.dump(run(json.load(sys.stdin)), sys.stdout, allow_nan=False)
    print()
