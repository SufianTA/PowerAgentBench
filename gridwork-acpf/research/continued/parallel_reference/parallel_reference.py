"""Fixed-dispatch common-target PV equivalents with opt-in MATPOWER slack-P sharing."""

from dataclasses import dataclass
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "aggregate"))
from equivalent import SourceUnit, UnsupportedCase, prepare


@dataclass
class ParallelReference:
    equivalent: object
    source_positions: tuple
    source_count: int
    units: tuple
    merged_row: int
    reference_bus: int
    enforce_q_limits: bool

    @property
    def case(self):
        return self.equivalent.case

    def source_results(self, readings, *, solved_reference_bus, reference_q_stages=None):
        """Expand solved pairs in source order after checking the reference policy."""
        if solved_reference_bus != self.reference_bus:
            raise UnsupportedCase("native reference reassignment requires a separate profile")
        collapsed = self.equivalent.source_results(readings)
        p, q = collapsed[self.merged_row]
        lower = math.fsum(unit.qmin_mvar for unit in self.units)
        upper = math.fsum(unit.qmax_mvar for unit in self.units)
        # AC solver noise near a boundary is not evidence that the original reference
        # can remain unconstrained. The floor is in Mvar, independent of system base.
        margin = max(1e-7, 1e-12 * max(abs(lower), abs(upper)))
        if self.enforce_q_limits:
            if reference_q_stages is None:
                raise UnsupportedCase("requires reference Q from every native Q-limit stage")
            stages = tuple(reference_q_stages)
            if not stages or not all(math.isfinite(x) for x in stages) or not math.isclose(
                stages[-1], q, rel_tol=1e-10, abs_tol=1e-7
            ):
                raise UnsupportedCase("missing or inconsistent native reference Q-limit trace")
            if any(not lower + margin < demand < upper - margin for demand in (*stages, q)):
                raise UnsupportedCase("reference Q is at, outside or unresolved near aggregate capability")
        out = [(0.0, 0.0)] * self.source_count
        for original, reading in zip(self.source_positions, collapsed):
            out[original] = reading
        residual = p - math.fsum(unit.p_mw for unit in self.units[1:])
        width = upper - lower
        for pos, unit in enumerate(self.units):
            if abs(width) < 10 * sys.float_info.epsilon:
                share = (q - lower) / len(self.units)
            else:
                share = (q - lower) * (unit.qmax_mvar - unit.qmin_mvar) / (width + sys.float_info.epsilon)
            out[unit.row] = (residual if pos == 0 else unit.p_mw, unit.qmin_mvar + share)
        return out


def prepare_parallel(case, *, enforce_q_limits):
    """Keep one physical reference and allocate the first online reference unit's P residual.

    The supplied native solve must use this same reference and the indicated AC limit
    policy. Machine results use MATPOWER's bookkeeping convention, not metered dispatch.
    """
    if type(enforce_q_limits) is not bool:
        raise UnsupportedCase("explicit boolean Q-limit policy required")
    references = [bus[0] for bus in case["bus"] if bus[1] == 3]
    if len(references) != 1:
        raise UnsupportedCase("requires exactly one reference bus")
    ref = references[0]
    rows = case["gen"]
    for row in rows:
        if len(row) < 10 or not all(math.isfinite(x) for x in row[:10]):
            raise UnsupportedCase("incomplete or nonfinite generator row")
    online = [i for i, g in enumerate(rows) if g[0] == ref and g[7] > 0]
    if not online:
        raise UnsupportedCase("reference bus has no available source")
    original = [rows[i] for i in online]
    if len({r[5] for r in original}) != 1 or original[0][5] <= 0:
        raise UnsupportedCase("requires a common positive voltage target on the reference bus")
    for r in original:
        if r[3] < r[4] or any(r[10:16]) or (r[9] < 0 and r[8] == 0):
            raise UnsupportedCase("unsupported reference capability or dispatchable load")
    units = tuple(SourceUnit(i, rows[i][1], rows[i][4], rows[i][3]) for i in online)
    merged = list(original[0][:10])
    if len(online) > 1:
        for column in (1, 2, 3, 4, 6, 8, 9):
            merged[column] = math.fsum(row[column] for row in original)
    removed = set(online[1:])
    kept = tuple(i for i in range(len(rows)) if i not in removed)
    slim = dict(case)
    slim["gen"] = [merged if i == online[0] else rows[i] for i in kept]
    # The frozen adapter validates the remaining original source fields, aggregates
    # PV groups and drops OPF-only metadata from its internal power-flow case.
    equivalent = prepare(slim)
    return ParallelReference(equivalent, kept, len(rows), units, kept.index(online[0]), int(ref), enforce_q_limits)
