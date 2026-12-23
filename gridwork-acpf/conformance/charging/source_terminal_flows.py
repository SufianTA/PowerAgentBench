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
        if "native_index" in item and "native_index" in shunt and item["native_index"] != shunt["native_index"]:
            raise ValueError(f"native index differs from ownership for shunt {sid!r}")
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


def ownership_from_powerio_id_map(id_map):
    """Read explicit original-end ownership emitted on a PowerIO branch ID map.

    The shunt table's native label is encoded as 'shunt:<key>'. The positional
    index is also retained for auditing. Original-end tags work across tap flips.
    """
    if not isinstance(id_map, dict) or not isinstance(id_map.get("branch"), dict):
        raise ValueError("powerio_id_map requires a branch object")
    output, indices, labels = [], set(), set()
    for cid, branch_map in id_map["branch"].items():
        if not isinstance(branch_map, dict):
            raise ValueError(f"invalid PowerIO entry for circuit {cid!r}")
        charging = branch_map.get("terminal_charging", {})
        if not isinstance(charging, dict):
            raise ValueError(f"invalid terminal_charging for circuit {cid!r}")
        for end, native in charging.items():
            if end not in ENDS or not isinstance(native, dict) or native.get("table") != "shunt":
                raise ValueError(f"invalid PowerIO terminal charging entry for {cid!r} {end!r}")
            key = identity(native, "key")
            index = native.get("index")
            if type(index) is not int or index < 0:
                raise ValueError("PowerIO charging entry requires a nonnegative native index")
            sid = f"shunt:{key}"
            if index in indices or sid in labels:
                raise ValueError(f"duplicate native PowerIO charging shunt {sid!r} at index {index}")
            labels.add(sid)
            indices.add(index)
            output.append({"shunt_id": sid, "circuit_id": cid, "end": end, "native_index": index,
                           "provenance": f"PowerIO id_map.branch[{cid!r}].terminal_charging[{end!r}]"})
    return output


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
        if ("ownership" in data) == ("powerio_id_map" in data):
            raise ValueError("supply exactly one of ownership or powerio_id_map")
        owners = (data["ownership"] if "ownership" in data else
                  ownership_from_powerio_id_map(data["powerio_id_map"]))
        result = source_terminal_flows(data["branches"], data["shunts"], owners)
        if "powerio_id_map" in data:
            result["native"]["powerio_id_map"] = data["powerio_id_map"]
        output = json.dumps(result, allow_nan=False, indent=2)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"source_terminal_flows: {exc}\n")
    print(output)


if __name__ == "__main__":
    main()
