"""Project an exact bus reactive-power total onto independent online unit Q bounds."""

import argparse
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import json


def exact(value):
    """Read the finite decimal as written. Fraction arithmetic then stays exact."""
    if isinstance(value, Fraction):
        return value
    try:
        parsed = Decimal(str(value))
        if not parsed.is_finite():
            raise ValueError("expected a finite decimal")
        return Fraction(parsed)
    except InvalidOperation as exc:
        raise ValueError("expected a finite decimal") from exc


def decimal_text(value):
    """Render a terminating rational exactly, independent of the decimal context."""
    denominator = value.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    if denominator != 1:
        raise ValueError("a terminating decimal is required")
    places = max(twos, fives)
    scaled = abs(value.numerator) * 2 ** (places - twos) * 5 ** (places - fives)
    digits = str(scaled).zfill(places + 1)
    if places:
        digits = digits[:-places] + "." + digits[-places:]
    return ("-" if value < 0 else "") + digits


def intervals(total, boxes):
    """Return tight coordinate ranges, or None when no allocation attains total."""
    if not boxes or any(lo > hi for lo, hi in boxes):
        raise ValueError("give at least one unit, each with lower bound <= upper bound")
    floor = sum(lo for lo, _ in boxes)
    ceiling = sum(hi for _, hi in boxes)
    if total < floor or total > ceiling:
        return None
    return [
        (max(lo, total - (ceiling - hi)), min(hi, total - (floor - lo)))
        for lo, hi in boxes
    ]


def construct(total, boxes, pin=None):
    """Produce one allocation, optionally fixing one zero-based unit to an exact value."""
    working = list(boxes)
    if pin is not None:
        index, value = pin
        if (
            not 0 <= index < len(boxes)
            or not boxes[index][0] <= value <= boxes[index][1]
        ):
            raise ValueError("pinned unit or value is outside the specified bounds")
        working[index] = (value, value)
    if intervals(total, working) is None:
        raise ValueError(
            "no allocation can satisfy this total and the specified bounds"
        )
    remaining = total - sum(lo for lo, _ in working)
    allocation = []
    for lo, hi in working:
        added = min(remaining, hi - lo)
        allocation.append(lo + added)
        remaining -= added
    assert remaining == 0
    return allocation


def summarize(total, boxes, pin=None):
    ranges = intervals(total, boxes)
    result = {
        "total": decimal_text(total),
        "aggregate_bounds": [
            decimal_text(sum(x[0] for x in boxes)),
            decimal_text(sum(x[1] for x in boxes)),
        ],
    }
    if ranges is None:
        return {**result, "feasible": False}
    point = construct(total, boxes, pin)
    return {
        **result,
        "feasible": True,
        "unit_intervals": [[decimal_text(lo), decimal_text(hi)] for lo, hi in ranges],
        "one_allocation": [decimal_text(v) for v in point],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--total", required=True, help="bus Q, in the same units as the unit bounds"
    )
    parser.add_argument(
        "--unit",
        required=True,
        action="append",
        nargs=2,
        metavar=("LO", "HI"),
        help="one online unit's lower and upper Q; repeat in source order",
    )
    parser.add_argument(
        "--pin",
        nargs=2,
        metavar=("UNIT", "Q"),
        help="optional one-based unit ordinal and fixed Q",
    )
    args = parser.parse_args()
    try:
        pin = (int(args.pin[0]) - 1, exact(args.pin[1])) if args.pin else None
        result = summarize(
            exact(args.total), [(exact(lo), exact(hi)) for lo, hi in args.unit], pin
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
