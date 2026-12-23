"""A source-mapped PV equivalent for fixed-dispatch MATPOWER v2 AC power flow.

The internal case is for power flow only. Its unit-level Q output is reconstructed
under MATPOWER's finite-range sharing convention and is not a measured dispatch.
"""
from collections import defaultdict
from dataclasses import dataclass
import math


class UnsupportedCase(ValueError):
    pass


@dataclass(frozen=True)
class SourceUnit:
    row: int
    p_mw: float
    qmin_mvar: float
    qmax_mvar: float


@dataclass
class Equivalent:
    case: dict
    source_groups: list
    source_count: int

    def source_results(self, solved_generators):
        """Return (P,Q) pairs in original order from solved internal (P,Q) pairs."""
        if len(solved_generators) != len(self.source_groups):
            raise ValueError("wrong number of equivalent generator readings")
        result = [(0.0, 0.0)] * self.source_count
        for group, (p, q) in zip(self.source_groups, solved_generators):
            if not all(math.isfinite(x) for x in (p, q)):
                raise ValueError("nonfinite native generator reading")
            if len(group) == 1:
                result[group[0].row] = (p, q)
                continue
            if not math.isclose(p, math.fsum(g.p_mw for g in group), abs_tol=1e-6, rel_tol=1e-10):
                raise ValueError("active dispatch changed at a fixed-dispatch PV equivalent")
            lower = math.fsum(g.qmin_mvar for g in group)
            width = math.fsum(g.qmax_mvar - g.qmin_mvar for g in group)
            for g in group:
                share = (g.qmax_mvar - g.qmin_mvar) / width if width else 1.0 / len(group)
                result[g.row] = (g.p_mw, g.qmin_mvar + (q - lower) * share)
        return result


def prepare(case):
    """Keep PQ sources, compact local common-target PV groups and index every unit."""
    if str(case.get("version")) != "2" or not math.isfinite(case["baseMVA"]) or case["baseMVA"] <= 0:
        raise UnsupportedCase("requires MATPOWER v2 on a positive finite base")
    allowed = {"version", "baseMVA", "bus", "branch", "gen", "gencost", "bus_name", "gentype", "genfuel"}
    if set(case) - allowed:
        raise UnsupportedCase("unexpected case extensions outside this fixed-control profile")
    buses = {}
    for row in case["bus"]:
        number, kind = row[:2]
        if not float(number).is_integer() or number <= 0 or number in buses or kind not in (1, 2, 3):
            raise UnsupportedCase("requires distinct positive bus IDs and energized PQ, PV or reference buses")
        buses[number] = kind
    if list(buses.values()).count(3) != 1:
        raise UnsupportedCase("requires one reference bus")
    groups = defaultdict(list)
    for i, row in enumerate(case["gen"]):
        if len(row) < 10 or not all(math.isfinite(x) for x in row[:10]) or row[0] not in buses:
            raise UnsupportedCase("incomplete generator row, unknown bus or nonfinite parameter")
        if row[7] <= 0:
            continue
        if row[3] < row[4]:
            raise UnsupportedCase("reversed reactive limits")
        if any(row[10:16]):
            raise UnsupportedCase("capability-curve parameters require a separate profile")
        # Negative generator demand can encode a dispatchable load with its own PF constraint.
        if row[9] < 0 and row[8] == 0:
            raise UnsupportedCase("dispatchable loads require a separate profile")
        groups[row[0]].append(i)

    internal, mapping = [], []
    for bus, kind in buses.items():
        ids = groups[bus]
        if kind in (2, 3) and not ids:
            raise UnsupportedCase(f"regulated bus {bus} has no online generator")
        if kind == 3 and len(ids) != 1:
            raise UnsupportedCase("parallel reference units need an explicit slack-P allocation policy")
        if kind == 2 and len({case["gen"][i][5] for i in ids}) != 1:
            raise UnsupportedCase(f"conflicting online voltage targets at bus {bus}")
        blocks = [ids] if kind == 2 else [[i] for i in ids]
        for block in blocks:
            rows = [case["gen"][i] for i in block]
            merged = list(rows[0][:10])
            if len(block) > 1:
                for column in (1, 2, 3, 4, 6, 8, 9):
                    merged[column] = math.fsum(row[column] for row in rows)
            internal.append(merged)
            mapping.append(tuple(SourceUnit(i, case["gen"][i][1], case["gen"][i][4], case["gen"][i][3])
                                 for i in block))
    out = {"version": "2", "baseMVA": case["baseMVA"], "bus": [list(row) for row in case["bus"]],
           "branch": [list(row) for row in case["branch"]], "gen": internal}
    return Equivalent(out, mapping, len(case["gen"]))
