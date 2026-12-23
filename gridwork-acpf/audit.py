"""Independent scalar network evaluation for a balanced MATPOWER AC solution."""
import cmath
import math


def finite(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Expected a finite numeric value")
    return value


def bus_id(value):
    x = finite(value)
    if x != int(x) or abs(x) >= 2**53:
        raise ValueError("Invalid MATPOWER bus identity")
    return int(x)


def validate_dclines(case, source):
    """Refuse unsupported converter injections; offline rows have no physical effect."""
    # A source DC line changes nodal injections at both converters. The
    # AC-only terminal contract has no observations for those converters.
    dc_lines = case.get("dcline", [])
    if hasattr(dc_lines, "tolist"):
        dc_lines = dc_lines.tolist()
    if not isinstance(dc_lines, (list, tuple)):
        raise ValueError("MATPOWER dcline must be a matrix")
    for i, line in enumerate(dc_lines, 1):
        if hasattr(line, "tolist"):
            line = line.tolist()
        if not isinstance(line, (list, tuple)) or len(line) < 17:
            raise ValueError(f"Incomplete MATPOWER dcline row {i}: expected at least 17 columns")
        for col in (0, 1):
            endpoint = line[col]
            if hasattr(endpoint, "item"):
                endpoint = endpoint.item()
            if bus_id(endpoint) not in source:
                raise ValueError(f"Unknown bus in MATPOWER dcline row {i}")
        status = line[2]
        if hasattr(status, "item"):
            status = status.item()
        if type(status) not in (int, float) or status not in (0, 1):
            raise ValueError(f"Invalid MATPOWER dcline status at row {i}: expected 0 or 1")
        if status == 1:
            raise ValueError(f"Active MATPOWER dcline at row {i} needs DC converter terminal accounting")


def evaluate(case, result, enforce_q_limits=False, tolerance=1e-6, *,
             check_terminal_reports=True, observe=None):
    """Reconstruct terminal currents, bus balances, and regulating-bus constraints.

    Array positions follow the original branch records, including parallel circuits.
    Report bus aggregate generation in MW/MVAr, and residuals on the system base.
    """
    base = float(case["baseMVA"])
    buses = {int(b[0]): b for b in case["bus"]}
    validate_dclines(case, buses)
    ids = [int(i) for i in result["bus_ids"]]
    if ids != list(buses) or len(ids) != len(result["vm_pu"]) or len(ids) != len(result["va_deg"]):
        raise ValueError("Bus identity, order or result length differs from input")
    volts = {i: cmath.rect(m, math.radians(a)) for i, m, a in
             zip(ids, result["vm_pu"], result["va_deg"]) if m is not None and a is not None}
    active = {i for i, b in buses.items() if int(b[1]) != 4}
    if any(i not in volts or not math.isfinite(abs(volts[i])) or abs(volts[i]) == 0 for i in active):
        raise ValueError("Invalid voltage on an in-service bus")
    gens = {i: [] for i in buses}
    for gen in case["gen"]:
        if gen[7] > 0:
            gens[int(gen[0])].append(gen)
    net = {i: 0j for i in active}
    error = {"generation_pu": 0.0, "terminal_power_pu": 0.0, "p_balance_pu": 0.0, "q_balance_pu": 0.0,
             "voltage_control_pu": 0.0, "slack_angle_rad": 0.0, "q_bound_pu": 0.0}
    def record(name, value):
        value = abs(float(value))
        if not math.isfinite(value):
            raise ValueError("Non-finite residual")
        error[name] = max(error[name], value)
    if check_terminal_reports and any(len(result[s]) != len(case["branch"]) for s in
                                      ("branch_from_mva", "branch_to_mva")):
        raise ValueError("Branch count mismatch")
    for index, line in enumerate(case["branch"]):
        f, t = int(line[0]), int(line[1])
        sf = st = 0j
        if line[10] > 0 and f in active and t in active:
            tap = cmath.rect(line[8] or 1.0, math.radians(line[9]))
            vf, vt = volts[f], volts[t]
            series_i = (vf / tap - vt) / complex(line[2], line[3])
            half_shunt = complex(0, line[4] / 2)
            i_f = (series_i + vf / tap * half_shunt) / tap.conjugate()
            i_t = -series_i + vt * half_shunt
            sf, st = vf * i_f.conjugate() * base, vt * i_t.conjugate() * base
            net[f] += sf
            net[t] += st
        if check_terminal_reports:
            for side, computed in (("from", sf), ("to", st)):
                reported = complex(*result[f"branch_{side}_mva"][index])
                diff = (reported - computed) / base
                record("terminal_power_pu", max(abs(diff.real), abs(diff.imag)))
                if observe is not None:
                    location = f"branch:{index + 1}:{side}"
                    observe(location, "terminal_P", "MW", computed.real, reported.real, base)
                    observe(location, "terminal_Q", "MVAr", computed.imag, reported.imag, base)
    if len(result["generation_by_bus_mva"]) != len(ids):
        raise ValueError("Generator bus totals do not match the bus rows")
    generation = []
    for k, i in enumerate(ids):
        if i not in active:
            continue
        b, online, v = buses[i], gens[i], volts[i]
        total = net[i] + complex(b[4], -b[5]) * abs(v)**2 + complex(b[2], b[3])
        pg, qg = sum(g[1] for g in online), sum(g[2] for g in online)
        kind = int(b[1])
        if online:
            reported = complex(*result["generation_by_bus_mva"][k])
            discrepancy = (reported - total) / base
            record("generation_pu", max(abs(discrepancy.real), abs(discrepancy.imag)))
            generation.append({"bus": i, "pg_mw": total.real, "qg_mvar": total.imag})
            if observe is not None:
                observe(f"bus:{i}", "reported_Pg", "MW", total.real, reported.real, base)
                observe(f"bus:{i}", "reported_Qg", "MVAr", total.imag, reported.imag, base)
        if kind != 3:
            record("p_balance_pu", (total.real - pg) / base)
            if observe is not None:
                observe(f"bus:{i}", "scheduled_Pg", "MW", pg, total.real, base)
        if kind == 1 or not online:
            record("q_balance_pu", (total.imag - qg) / base)
            if observe is not None:
                observe(f"bus:{i}", "scheduled_Qg", "MVAr", qg, total.imag, base)
        if kind in (2, 3) and online:
            target = online[0][5]
            dv = abs(v) - target
            if enforce_q_limits and kind == 2:
                lo, hi = sum(float(g[4]) for g in online), sum(float(g[3]) for g in online)
                record("q_bound_pu", max(0., lo - total.imag, total.imag - hi) / base)
                if dv > tolerance:
                    record("q_bound_pu", (total.imag - lo) / base)
                elif dv < -tolerance:
                    record("q_bound_pu", (total.imag - hi) / base)
            else:
                record("voltage_control_pu", dv)
        if kind == 3:
            theta = cmath.phase(v) - math.radians(b[8])
            record("slack_angle_rad", math.remainder(theta, 2*math.pi))
            if observe is not None:
                expected = math.radians(b[8])
                observe(f"bus:{i}", "slack_angle", "rad", expected,
                        expected + math.remainder(theta, 2*math.pi), 1.0)
    return {"passed": all(x <= tolerance for x in error.values()), "tolerance": tolerance,
            "max_errors": error, "generation_by_bus": generation}
