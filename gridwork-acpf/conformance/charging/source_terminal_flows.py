"""Reassemble original circuit terminal powers from explicitly owned native elements.

All P and Q values are signed powers entering the element from its terminal bus.
Bus IDs for branches and shunts must use the same identity namespace.
"""
import argparse
from copy import deepcopy
import json
import math
import sys


ENDS = ("from", "to")
QUANTITIES = (("p", "mw"), ("q", "mvar"))


def rows(items, table):
    if not isinstance(items, list) or any(not isinstance(row, dict) for row in items):
        raise ValueError(f"{table} must be a list of objects")
    return items


def identity(row, field):
    value = row.get(field)
    if type(value) is int or (isinstance(value, str) and value.strip()):
        return value
    raise ValueError(f"{field} requires a nonempty string or integer ID")


def index_rows(items, key):
    indexed = {}
    for row in items:
        identifier = identity(row, key)
        if identifier in indexed:
            raise ValueError(f"duplicate {key}: {identifier!r}")
        indexed[identifier] = row
    return indexed


def power(row, field):
    value = row.get(field)
    if type(value) not in (int, float):
        raise ValueError(f"{field} requires a finite number")
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError(f"{field} requires a finite number") from exc
    if not math.isfinite(value):
        raise ValueError(f"{field} requires a finite number")
    return value


def source_terminal_flows(branches, shunts, ownership):
    """Return retained native inputs, signed attribution rows, and source-circuit flows.

    Branches must already be oriented in source order. Ownership must cover
    every conversion_generated shunt exactly once. Physical shunts stay separate.
    The caller supplies the source circuit ID, end and provenance on every mapping.
    """
    circuits = index_rows(rows(branches, "branches"), "circuit_id")
    devices = index_rows(rows(shunts, "shunts"), "shunt_id")
    rows(ownership, "ownership")
    terms = {}
    for cid, branch in circuits.items():
        for end in ENDS:
            identity(branch, f"{end}_bus")
            for quantity, unit in QUANTITIES:
                column = f"{quantity}_{end}_{unit}"
                terms[cid, column] = [power(branch, column)]

    generated = set()
    physical = []
    for sid, shunt in devices.items():
        identity(shunt, "bus")
        power(shunt, "p_mw")
        power(shunt, "q_mvar")
        if shunt.get("kind") == "conversion_generated":
            generated.add(sid)
        elif shunt.get("kind") == "physical":
            physical.append(shunt)
        else:
            raise ValueError(f"shunt {sid!r} requires kind physical or conversion_generated")

    attributed = []
    assigned = set()
    for item in ownership:
        sid = identity(item, "shunt_id")
        cid = identity(item, "circuit_id")
        end = item.get("end")
        if sid not in devices or cid not in circuits:
            raise ValueError(f"unknown shunt or source circuit in ownership: {sid!r}, {cid!r}")
        if sid in assigned:
            raise ValueError(f"shunt {sid!r} has multiple ownership rows")
        if sid not in generated:
            raise ValueError(f"physical shunt {sid!r} cannot be attributed to a source circuit")
        if end not in ENDS:
            raise ValueError(f"shunt {sid!r} requires source end 'from' or 'to'")
        if not isinstance(item.get("provenance"), str) or not item["provenance"].strip():
            raise ValueError(f"shunt {sid!r} requires ownership provenance")
        shunt = devices[sid]
        if shunt["bus"] != circuits[cid][f"{end}_bus"]:
            raise ValueError(f"shunt {sid!r} bus does not match {cid!r} {end} endpoint")
        for quantity, unit in QUANTITIES:
            terms[cid, f"{quantity}_{end}_{unit}"].append(power(shunt, f"{quantity}_{unit}"))
        assigned.add(sid)
        attributed.append({**item, "bus": shunt["bus"], "p_mw": shunt["p_mw"], "q_mvar": shunt["q_mvar"]})
    if assigned != generated:
        missing = [sid for sid in devices if sid in generated and sid not in assigned]
        raise ValueError(f"unassigned conversion-generated shunts: {missing}")

    source = deepcopy(branches)
    for branch in source:
        for end in ENDS:
            for quantity, unit in QUANTITIES:
                column = f"{quantity}_{end}_{unit}"
                try:
                    branch[column] = math.fsum(terms[branch["circuit_id"], column])
                except OverflowError as exc:
                    raise ValueError(f"nonfinite reassembled {column} for circuit {branch['circuit_id']!r}") from exc

    return {"source_branches": source, "retained_physical_shunts": deepcopy(physical),
            "attributions": deepcopy(attributed),
            "native": {"branches": deepcopy(branches), "shunts": deepcopy(shunts),
                       "ownership": deepcopy(ownership)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="-", help="JSON file, or - for stdin")
    args = parser.parse_args()
    try:
        if args.input == "-":
            data = json.load(sys.stdin)
        else:
            with open(args.input, encoding="utf-8") as stream:
                data = json.load(stream)
        if not isinstance(data, dict):
            raise ValueError("input must be a JSON object")
        result = source_terminal_flows(data["branches"], data["shunts"], data["ownership"])
        output = json.dumps(result, allow_nan=False, indent=2)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"source_terminal_flows: {exc}\n")
    print(output)


if __name__ == "__main__":
    main()
