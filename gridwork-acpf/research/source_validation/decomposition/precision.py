"""Bound the AC terminal residual explainable by declared nearest-rounding steps."""
import cmath
import math

from decompose import SIDES, UNITS, Unavailable, case_model, read_state, scalar, terminals


def nonnegative(value, name):
    if scalar(value, name) < 0:
        raise Unavailable(name + " must be nonnegative")
    return value


def precision_review(case, state, vm_step_pu, va_step_deg, p_step_mw, q_step_mvar,
                     threshold=0.001, rows=False):
    """Return conditional error envelopes for one run, in source branch order.

    All four steps are full quantization increments under rounding to nearest.
    Each observed scalar lies within half its step of its pre-rounded value.
    Zero denotes treating that field as exact. Network parameters are held fixed.
    """
    resolutions = {"vm_step_pu": vm_step_pu, "va_step_deg": va_step_deg,
                   "p_step_mw": p_step_mw, "q_step_mvar": q_step_mvar}
    for name, step in resolutions.items():
        nonnegative(step, name)
    nonnegative(threshold, "threshold")
    buses, branches, base = case_model(case)
    voltage, exports = read_state(state, buses, branches)
    magnitudes = dict(zip(state["bus_ids"], state["vm_pu"]))
    directions = {bus: cmath.rect(1., math.radians(angle))
                  for bus, angle in zip(state["bus_ids"], state["va_deg"])}
    dm = vm_step_pu / 2
    # Each endpoint angle can move by half a step in opposite directions.
    angle = math.radians(min(va_step_deg, 180.))
    one_minus_cos = 2 * math.sin(angle / 2)**2
    sin_bound = math.sin(min(angle, math.pi / 2))
    max_chord = 2 * math.sin(angle / 2)
    stats = {unit: {"components": 0, "raw_above_threshold": 0,
                    "compatible_with_precision_or_tolerance": 0, "resolved_above_threshold": 0,
                    "max_abs_residual": 0., "max_rounding_envelope": 0.,
                    "max_numeric_allowance": 0., "max_abs_residual_lower_bound": 0.}
             for unit in UNITS}
    details = []
    for index, (start, end, y) in enumerate(branches):
        calculated = terminals(voltage, start, end, y, base)
        for side, (bus, remote, y_self, y_mutual) in enumerate(
                ((start, end, y[0], y[1]), (end, start, y[3], y[2]))):
            m, n = magnitudes[bus], magnitudes[remote]
            square_error = dm * (2 * m + dm)
            product_error = dm * (m + n + dm)
            product_upper = (m + dm) * (n + dm)
            a = base * y_self.conjugate()
            # S_local = a*m^2 + d*m*n with the reported relative phase in d.
            d = base * y_mutual.conjugate() * directions[bus] * directions[remote].conjugate()
            observed = exports[side][index]
            diff = observed - calculated[side]
            for unit, part, perp, power_step in (
                    ("MW", "real", "imag", p_step_mw), ("MVAr", "imag", "real", q_step_mvar)):
                proj = abs(getattr(d, part))
                # Rotating d by delta changes a coordinate by at most this much.
                # An angle shared by both ends of a self-loop cancels exactly.
                angular_error = 0. if bus == remote else min(
                    proj * one_minus_cos + abs(getattr(d, perp)) * sin_bound, abs(d) * max_chord)
                envelope = (abs(getattr(a, part)) * square_error + proj * product_error
                            + product_upper * angular_error + power_step / 2)
                # A floating-point cushion for ordinary double-precision arithmetic
                # in two differently associated evaluations of the branch equations.
                scale = abs(a) * (m + dm)**2 + abs(d) * product_upper + abs(observed) + envelope
                numeric = 64 * math.ulp(scale)
                residual = getattr(diff, part)
                for key, val in (("rounding envelope", envelope), ("numeric allowance", numeric),
                                 ("reconstruction residual", residual)):
                    scalar(val, key)
                lower = max(0., abs(residual) - envelope - numeric)
                resolved = lower > threshold
                label = ("resolved_above_threshold" if resolved else
                         "compatible_with_precision_or_tolerance")
                entry = stats[unit]
                entry["components"] += 1
                entry["raw_above_threshold"] += int(abs(residual) > threshold)
                entry[label] += 1
                for key, val in (("max_abs_residual", abs(residual)), ("max_rounding_envelope", envelope),
                                 ("max_numeric_allowance", numeric), ("max_abs_residual_lower_bound", lower)):
                    entry[key] = max(entry[key], val)
                if rows:
                    details.append({"row": index + 1, "from_bus": start, "to_bus": end, "side": SIDES[side],
                                    "unit": unit, "residual": residual, "rounding_envelope": envelope,
                                    "numeric_allowance": numeric, "abs_residual_lower_bound": lower,
                                    "classification": label})
    result = {"schema": "powergrid.terminal-rounding-envelope.v1", "status": "compared",
              "assumption": "Independent scalar rounding to nearest within half the declared step; "
                            "fixed source branch model and aligned terminal rows.",
              "interpretation": "Resolved means the absolute reconstruction residual exceeds the "
                                "declared rounding envelope, numeric allowance and comparison threshold. "
                                "Compatibility is a componentwise outer bound. Neither classification identifies cause.",
              "resolutions": resolutions, "threshold_MW_or_MVAr": threshold, "by_unit": stats}
    if rows:
        result["component_rows"] = details
    return result
