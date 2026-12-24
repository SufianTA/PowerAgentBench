"""Source-equation checks for the two registered three-bus REF fixtures only."""
import cmath
import math


# MATPOWER source order; series R/X and total charging susceptance in pu.
BRANCHES = (("1", "2", .02, .19, .012),
            ("2", "3", .02, .12, .012),
            ("1", "3", .02, .24, .012))
DEMAND = {"1": 0j, "2": 8+5j, "3": 65+38j}
BASE = 100.0


def evaluate(name, item):
    """Use measured phasors to reconstruct oriented P/Q and bus generation."""
    if name not in {"ref_offline_first", "ref_online_first"}:
        raise ValueError("Expected one of the registered REF fixtures")
    buses, branches, generators = (item[k] for k in ("bus", "branch", "gen"))
    if (set(buses) != set(DEMAND)
            or set(branches) != {f"{i}-{j}" for i, j, *_ in BRANCHES}
            or set(generators) != {"bus-1", "bus-1-2", "bus-2-2"}):
        raise ValueError("Unrecognized REF source coordinates")
    # Subtract the reference angle so an arbitrary common rotation is immaterial.
    v = {i: cmath.rect(b["vm_pu"], math.radians(math.remainder(
        b["va_deg"] - buses["1"]["va_deg"], 360))) for i, b in buses.items()}
    required = dict(DEMAND)
    terminal_error = 0.0
    for i, j, r, x, charging in BRANCHES:
        series = (v[i] - v[j]) / complex(r, x)
        currents = (series + .5j * charging * v[i], -series + .5j * charging * v[j])
        for end, bus, current in zip(("from", "to"), (i, j), currents):
            power = BASE * v[bus] * current.conjugate()
            required[bus] += power
            row = branches[f"{i}-{j}"]
            terminal_error = max(terminal_error, abs(power.real - row[f"p_{end}_mw"]),
                                 abs(power.imag - row[f"q_{end}_mvar"]))
    def reading(unit):
        row = generators[unit]
        return complex(row["p_mw"], row["q_mvar"])

    gp = {"1": reading("bus-1") + reading("bus-1-2"), "2": reading("bus-2-2"), "3": 0j}
    gap = {k: gp[k] - required[k] for k in gp}
    offline = reading("bus-1" if name == "ref_offline_first" else "bus-1-2")
    checks = {"max_terminal_component_gap_mw_or_mvar": terminal_error,
              "max_bus_active_gap_mw": max(abs(a.real) for a in gap.values()),
              "max_bus_reactive_gap_mvar": max(abs(a.imag) for a in gap.values()),
              "offline_abs_p_mw": abs(offline.real), "offline_abs_q_mvar": abs(offline.imag),
              "online_pv_active_gap_mw": abs(gp["2"].real - 28)}
    dv = max(abs(buses["1"]["vm_pu"]-1.035), abs(buses["2"]["vm_pu"]-1.055))
    return {**checks, "max_regulated_vm_gap_pu": dv,
            "passes_1e_6_pu": max(checks.values()) / BASE <= 1e-6 and dv <= 1e-6}
