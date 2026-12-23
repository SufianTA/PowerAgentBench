"""PowerIO v0.12.5 component IDs for raw MATPOWER v2 source matrices.

Scope: ordinary MATPOWER matrices, without externally supplied component UIDs.
Use original row order, before bus reindexing, sorting, or removing offline rows.
Source: powerio-tx/src/network.rs assign_missing_component_ids and
powerio-tx/src/format/matpower/rows.rs bus_row at tag v0.12.5.
"""
from collections import Counter


def _assign(stem, counts):
    counts[stem] += 1
    return stem if counts[stem] == 1 else f"{stem}-{counts[stem]}"


def branch_ids(case_name, rows):
    """Return {zero-based branch source row: PowerIO branch UID}.

    The case name is supplied by the caller for provenance. A parallel branch
    in the opposite direction has a different stem and its own sequence.
    """
    counts = Counter()
    return {index: _assign(f"{int(row[0])}-{int(row[1])}", counts)
            for index, row in enumerate(rows)}


def generator_ids(case):
    """Return {zero-based generator source row: PowerIO generator UID}.

    PowerIO allocates shared bus stems to loads and shunts before generators.
    Status does not suppress identity assignment.
    """
    counts = Counter()
    for row in case["bus"]:
        stem = f"bus-{int(row[0])}"
        if row[2] != 0 or row[3] != 0:
            counts[stem] += 1
        if row[4] != 0 or row[5] != 0:
            counts[stem] += 1
    return {index: _assign(f"bus-{int(row[0])}", counts)
            for index, row in enumerate(case["gen"])}
