"""Manufacture balanced AC states. No product code, solver, or third-party imports."""
import cmath
import copy
import math
import random


def phasor(magnitude, angle):
    return cmath.rect(magnitude, math.radians(angle))


def pair(power):
    return [power.real, power.imag]


def multiply(row, vector):
    return sum(a * b for a, b in zip(row, vector))


def outer_stamp(matrix, coeff, row):
    # General passive element stamp C^H diag(y) C. C maps bus to device voltage.
    for i, left in enumerate(row):
        for j, right in enumerate(row):
            matrix[i][j] += left.conjugate() * coeff * right


def evaluate_ports(case, voltages):
    ids = [b[0] for b in case["bus"]]
    positions = {n: i for i, n in enumerate(ids)}
    values = [voltages.get(n, 0j) for n in ids]
    ybus = [[0j] * len(ids) for _ in ids]
    base = case["baseMVA"]
    for i, bus in enumerate(case["bus"]):
        ybus[i][i] += complex(bus[4], bus[5]) / base
    starts, ends = [], []
    for br in case["branch"]:
        if br[10] == 0:
            starts.append(0j)
            ends.append(0j)
            continue
        left = [0j] * len(ids)
        right = left.copy()
        left[positions[br[0]]] = 1 / phasor(br[8] or 1, br[9])
        right[positions[br[1]]] = 1
        y = 1 / complex(br[2], br[3])
        charging = 0.5j * br[4]
        outer_stamp(ybus, y, [a - b for a, b in zip(left, right)])
        outer_stamp(ybus, charging, left)
        outer_stamp(ybus, charging, right)
        u, v = multiply(left, values), multiply(right, values)
        # Power on either side of the ideal lossless transformer is equal.
        starts.append(base * u * ((y + charging) * u - y * v).conjugate())
        ends.append(base * v * ((y + charging) * v - y * u).conjugate())
    power = {n: base * values[i] * multiply(ybus[i], values).conjugate()
             for i, n in enumerate(ids)}
    terminal_sum = {b[0]: abs(values[i]) ** 2 * complex(b[4], -b[5])
                    for i, b in enumerate(case["bus"])}
    for br, start, end in zip(case["branch"], starts, ends):
        terminal_sum[br[0]] += start
        terminal_sum[br[1]] += end
    closure = max(abs(power[n] - terminal_sum[n]) / base for n in ids)
    if closure > 1e-11:
        raise ArithmeticError(f"port/nodal closure {closure} pu")
    return power, starts, ends, closure


def source(seed):
    rng = random.Random(seed)
    k = seed - 1211
    base = [60, 100, 125, 200, 75][k % 5]
    a, b, c, d, iso, e, f, *extras = rng.sample(range(21, 6500, 7), 10)
    chosen = extras[:k % 4]
    kinds = {a: 3, b: 2, c: 1, d: 1, iso: 4, **{n: 1 for n in chosen}}
    if k % 3 == 0:
        kinds.update({e: 3, f: 1})
    mag = {n: rng.uniform(.985, 1.03) for n in kinds}
    ang = {n: rng.uniform(-8, 8) for n in kinds}
    mag[d], ang[d] = mag[c] - .019, ang[c] - 1.8
    if e in kinds:
        mag[f], ang[f] = mag[e] - .013, ang[e] - 1.5
    mode = ["basic", "target", "qmax", "qmin"][k % 4]
    profile = "basic" if mode == "basic" else "qlim"
    def branch(left, right, tapped=False, status=1):
        tap = rng.uniform(.92, .97) if k % 2 == 0 else rng.uniform(1.03, 1.1)
        shift = (1 if k % 4 < 2 else -1) * rng.uniform(2, 9)
        return [left, right, rng.uniform(.008, .03), rng.uniform(.08, .22),
                rng.uniform(.006, .045), 0, 0, 0, tap if tapped else 0,
                shift if tapped else 0, status, -360, 360]
    first, second = (a, b) if k % 2 == 0 else (b, a)
    transformer = branch(first, second, tapped=True)
    parallel = branch(first, second)
    lines = [transformer, parallel, branch(b, c), branch(c, a), branch(c, d),
             branch(iso, c, status=0)]
    lines.extend(branch(c, n) for n in chosen)
    if e in kinds:
        lines.append(branch(e, f))
    rng.shuffle(lines)
    magnitude = {n: mag[n] for n in kinds if n != iso}
    volts = {n: phasor(mag[n], ang[n]) for n in magnitude}
    buses = [[n, kind, 0, 0, rng.uniform(.05, .8), rng.uniform(-.8, .9),
              1, mag[n], ang[n], 115, 1, 1.12, .88] for n, kind in kinds.items()]
    rng.shuffle(buses)
    case = {"version": "2", "baseMVA": base, "bus": buses, "gen": [], "branch": lines}
    physical, starts, ends, closure = evaluate_ports(case, volts)
    generators, reported = [], {}
    owned = {a, b, c, e, *chosen}
    for row in buses:
        n = row[0]
        if n == iso:
            row[4:6] = [0, 0]
            reported[n] = 0j
            continue
        if n not in owned:
            row[2], row[3] = -physical[n].real, -physical[n].imag
            reported[n] = 0j
            continue
        pg, qg = rng.uniform(12, 45), rng.uniform(-3, 12)
        reported[n] = complex(pg, qg)
        row[2], row[3] = pair(reported[n] - physical[n])
        shares = [.35, .65] if n in (b, c) else [1.0]
        target = mag[n]
        low, high = qg - 30, qg + 30
        if n == b and mode == "qmax":
            target, high = mag[n] + .018, qg
        if n == b and mode == "qmin":
            target, low = mag[n] - .021, qg
        for share in shares:
            generators.append([n, share * pg, share * qg, share * high, share * low,
                               target, base, 1, 500, 0])
    generators.append([d, 13, -7, 33, -33, 1, base, 0, 50, 0])
    rng.shuffle(generators)
    case["gen"] = generators
    order = [r[0] for r in buses]
    rng.shuffle(order)
    if order == [r[0] for r in buses]:
        order.reverse()
    state = {"converged": True, "bus_ids": order,
             "vm_pu": [mag[n] if n != iso else None for n in order],
             "va_deg": [ang[n] if n != iso else None for n in order],
             "generation_by_bus_mva": [pair(reported[n]) for n in order],
             "branch_from_mva": [pair(x) for x in starts],
             "branch_to_mva": [pair(x) for x in ends]}
    info = dict(slack=a, pv=b, fixed=c, unowned=d, isolated=iso,
                second=e if e in kinds else None, second_load=f,
                transformer=lines.index(transformer), parallel=lines.index(parallel),
                mode=mode, profile=profile, closure_pu=closure)
    return case, state, info


def variants(seed):
    case, state, info = source(seed)
    base = case["baseMVA"]
    buses = state["bus_ids"]
    delta = .033 * base
    def emit(name, label, model=None, result=None, terminal=None, reference=None):
        return ({"id": f"{seed}/{name}", "case": case if model is None else model,
                 "solution": state if result is None else result, "profile": info["profile"],
                 "reference": state if reference is None else reference},
                {"family": name.split("/")[0], "expected": label, "terminal": terminal})
    yield emit("original", "accepted")
    s = copy.deepcopy(state)
    for i, angle in enumerate(s["va_deg"]):
        if angle is not None:
            s["va_deg"][i] += 360 * (1 if i % 2 else -1)
    yield emit("whole-turn", "accepted", result=s)
    s = copy.deepcopy(state)
    for key in ("bus_ids", "vm_pu", "va_deg", "generation_by_bus_mva"):
        s[key].reverse()
    yield emit("bus-permutation", "accepted", result=s)
    for row in range(len(case["branch"])):
        for side in ("from", "to"):
            for axis, quantity in enumerate(("P", "Q")):
                s = copy.deepcopy(state)
                s[f"branch_{side}_mva"][row][axis] += delta
                terminal = (f"branch:{row + 1}:{side}", "terminal_" + quantity)
                yield emit(f"terminal/{row + 1}/{side}/{quantity}", "inconsistent",
                           result=s, terminal=terminal)
    for i, n in enumerate(buses):
        if n != info["isolated"]:
            for key, step in (("vm_pu", .012), ("va_deg", 1.25)):
                s = copy.deepcopy(state)
                s[key][i] += step
                yield emit(f"{key}/{n}", "inconsistent", result=s)
        for axis, quantity in enumerate(("P", "Q")):
            s = copy.deepcopy(state)
            s["generation_by_bus_mva"][i][axis] += delta
            yield emit(f"reported-generation/{n}/{quantity}", "inconsistent", result=s)
    for scope in ("global", "second-island"):
        if scope == "second-island" and info["second"] is None:
            continue
        s = copy.deepcopy(state)
        for i, n in enumerate(buses):
            if n != info["isolated"] and (scope == "global" or n in
                                          (info["second"], info["second_load"])):
                s["va_deg"][i] += 2
        yield emit(f"slack-angle/{scope}", "inconsistent", result=s)
    for axis, quantity in enumerate(("P", "Q")):
        s = copy.deepcopy(state)
        for n, step in ((info["unowned"], delta), (info["slack"], -delta)):
            s["generation_by_bus_mva"][buses.index(n)][axis] += step
        yield emit(f"balanced-reports/{quantity}", "inconsistent", result=s)
        c = copy.deepcopy(case)
        s = copy.deepcopy(state)
        # Change demand and the claimed generation by exactly the same amount.
        # KCL then holds, but the fixed PQ machine schedule still differs.
        n = info["fixed"]
        next(row for row in c["bus"] if row[0] == n)[2 + axis] += delta
        s["generation_by_bus_mva"][buses.index(n)][axis] += delta
        yield emit(f"masked-fixed-schedule/{quantity}", "inconsistent", model=c, result=s)
        c = copy.deepcopy(case)
        for n, step in ((info["fixed"], delta), (info["slack"], -delta)):
            next(g for g in c["gen"] if g[0] == n and g[7])[1 + axis] += step
        yield emit(f"balanced-source-schedules/{quantity}", "inconsistent", model=c)
    c = copy.deepcopy(case)
    for unit, step in zip((g for g in c["gen"] if g[0] == info["fixed"]), (delta, -delta)):
        unit[1] += step
        unit[2] -= step
    yield emit("shared-unit-redispatch", "accepted", model=c)
    i, j = info["transformer"], info["parallel"]
    s = copy.deepcopy(state)
    for side in ("from", "to"):
        arr = s[f"branch_{side}_mva"]
        arr[i], arr[j] = arr[j], arr[i]
    if max(abs(x - y) for x, y in zip(state["branch_from_mva"][i],
                                        state["branch_from_mva"][j])) / base < .001:
        raise ArithmeticError("parallel exchange label too near tolerance")
    yield emit("parallel-swap", "inconsistent", result=s)
    s = copy.deepcopy(state)
    left, right = s["branch_from_mva"], s["branch_to_mva"]
    left[i], right[i] = right[i], left[i]
    if max(abs(x - y) for x, y in zip(left[i], right[i])) / base < .001:
        raise ArithmeticError("transformer exchange label too near tolerance")
    yield emit("transformer-end-swap", "inconsistent", result=s)
    for multiplier, label in ((.25, "accepted"), (4, "inconsistent")):
        s = copy.deepcopy(state)
        s["branch_to_mva"][i][1] -= base * multiplier * 1e-6
        yield emit(f"tolerance/{multiplier}", label, result=s)
    c = copy.deepcopy(case)
    pv = info["pv"]
    v = state["vm_pu"][buses.index(pv)]
    # Recompute the same physical state under revised control declarations.
    volts = {n: phasor(m, a) for n, m, a in zip(buses, state["vm_pu"], state["va_deg"])
             if m is not None}
    powers, left, right, _ = evaluate_ports(c, volts)
    s = copy.deepcopy(state)
    s["branch_from_mva"], s["branch_to_mva"] = [pair(z) for z in left], [pair(z) for z in right]
    for row in c["bus"]:
        if any(g[0] == row[0] and g[7] for g in c["gen"]):
            s["generation_by_bus_mva"][buses.index(row[0])] = pair(
                powers[row[0]] + complex(row[2], row[3]))
    q = s["generation_by_bus_mva"][buses.index(pv)][1]
    for gen in c["gen"]:
        if gen[0] == pv:
            gen[5] = v + .04
            gen[3], gen[4] = (q + 8.) / 2, (q - 12.) / 2
    yield emit("wrong-pv-control", "inconsistent", model=c, result=s)
