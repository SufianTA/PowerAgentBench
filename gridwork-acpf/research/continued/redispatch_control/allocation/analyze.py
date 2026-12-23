"""Rebuild the original-row reactive-allocation analysis from the pinned RTS-73 witness."""

import argparse
from collections import defaultdict
import copy
from decimal import Decimal
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from verify import compare, summarize
from witness import validate
from intervals import construct, decimal_text as text, exact, intervals


def repaired_allocation(vector, boxes, total, keep):
    """Keep the peak row at its native value; distribute only the measured total mismatch."""
    result = list(vector)
    delta = total - sum(result)
    for i, (lo, hi) in enumerate(boxes):
        if i == keep:
            continue
        shift = min(delta, hi - result[i]) if delta >= 0 else max(delta, lo - result[i])
        result[i] += shift
        delta -= shift
    if delta:
        return construct(total, boxes, (keep, result[keep]))
    return result


def analyze(archive, endpoint_file):
    if not __debug__:
        raise RuntimeError("Run the witness checks with Python assertions enabled")
    blob = archive.read_bytes()
    raw = gzip.decompress(blob)
    d = json.loads(raw)
    assert d["opf_status"]["success"] and summarize(d) == json.loads(
        endpoint_file.read_bytes()
    )
    case, w = d["original"], d["state"]
    assert validate(case, w)["passes"]
    # Numeric generator readings and limits are compared as decimal tokens in the public receipt.
    # AC equations are checked independently by the paired binary64 witness validator.
    dec = json.loads(raw, parse_float=Decimal)
    source = dec["original"]["gen"]
    if any(len(row) != 10 for row in source) or len(dec["original"]["gencost"]) != len(
        source
    ):
        raise ValueError(
            "The RTS-73 receipt must have rectangular Q limits and only active-power cost rows"
        )

    def gq(state, i):
        return exact(state["gen"][i][1])

    groups = defaultdict(list)
    for i, row in enumerate(source):
        if row[7] > 0:
            groups[int(row[0])].append(i)
    mask = [i for rows in groups.values() for i in rows]
    assert len(set(mask)) == len(mask)
    for i, r in enumerate(source):
        if r[7] <= 0:
            assert dec["state"]["gen"][i] == [0, 0]
    (ref,) = [int(b[0]) for b in case["bus"] if b[1] == 3]
    profiles = {}
    original_samples = {}
    ref_vec = {}
    bounds = {}
    for bus, rows in sorted(groups.items()):
        boxes = [(exact(source[i][4]), exact(source[i][3])) for i in rows]
        baseline = [gq(dec["state"], i) for i in rows]
        total = sum(baseline)
        tight = intervals(total, boxes)
        assert tight is not None and all(
            lo <= q <= hi for q, (lo, hi) in zip(baseline, tight)
        )
        bounds[bus] = boxes
        ref_vec[bus] = baseline
        original_samples[str(bus)] = {
            "source_rows": [i + 1 for i in rows],
            "opf_total_mvar": text(total),
            "original_q_mvar": list(map(text, baseline)),
            "boxes_mvar": [[text(lo), text(hi)] for lo, hi in boxes],
            "tight_intervals_mvar": [[text(lo), text(hi)] for lo, hi in tight],
        }
    for observation, obd in zip(d["observations"], dec["observations"], strict=True):
        if observation["arm"] != "matpower":
            continue
        assert observation["status"] == "assessed"
        st = observation["state"]
        ok = validate(case, st)
        assert ok["passes"]
        aligned = compare(
            {"status": "assessed", "state": w}, observation, ref, case["baseMVA"]
        )
        assert aligned["electrical_agreement"] and all(
            st[k] == w[k] for k in ("bus_ids", "branches", "gen_bus")
        )
        key = f"limits-{observation['limits']}_reverse-{observation['reverse']}"
        assert key not in profiles
        rank = max(mask, key=lambda i: abs(gq(obd["state"], i) - gq(dec["state"], i)))
        winner = int(source[rank][0])
        max_aggregate = Fraction(0)
        all_groups = {}
        for bus, rows in sorted(groups.items()):
            measured = [gq(obd["state"], i) for i in rows]
            total = sum(measured)
            delta = total - sum(ref_vec[bus])
            max_aggregate = max(max_aggregate, abs(delta))
            boxes = bounds[bus]
            own = intervals(total, boxes)
            assert own is not None and all(
                lo <= q <= hi for q, (lo, hi) in zip(measured, own)
            )
            all_groups[str(bus)] = {
                "q_mvar": list(map(text, measured)),
                "total_mvar": text(total),
                "total_minus_opf_mvar": text(delta),
            }
        rows = groups[winner]
        pos = rows.index(rank)
        base = ref_vec[winner]
        native = [gq(obd["state"], i) for i in rows]
        total = sum(base)
        boxes = bounds[winner]
        alternate = repaired_allocation(native, boxes, total, pos)
        assert alternate[pos] == native[pos] and sum(alternate) == total
        assert all(lo <= v <= hi for v, (lo, hi) in zip(alternate, boxes))
        hybrid = copy.deepcopy(w)
        for i, q in zip(rows, alternate):
            hybrid["gen"][i][1] = float(q)
        hybrid_ok = validate(case, hybrid)
        assert hybrid_ok["passes"]
        projected = intervals(total, boxes)
        edge_points = [construct(total, boxes, (pos, edge)) for edge in projected[pos]]
        assert all(
            sum(x) == total and all(lo <= q <= hi for q, (lo, hi) in zip(x, boxes))
            for x in edge_points
        )
        endpoint_checks = []
        for allocation in edge_points:
            edge_state = copy.deepcopy(w)
            for i, q in zip(rows, allocation, strict=True):
                edge_state["gen"][i][1] = float(q)
            check = validate(case, edge_state)
            assert check["passes"]
            endpoint_checks.append(check["maxima"])
        profiles[key] = {
            "whole_witness_checks": ok,
            "whole_electrical_agreement": aligned,
            "max_abs_group_q_gap_mvar": text(max_aggregate),
            "peak_source_row": rank + 1,
            "peak_bus": winner,
            "max_abs_unit_gap_mvar": text(abs(native[pos] - base[pos])),
            "all_groups": all_groups,
            "same_total_alternative": {
                "q_mvar": list(map(text, alternate)),
                "opf_total_mvar": text(total),
                "whole_witness_checks": hybrid_ok,
            },
            "peak_interval_endpoint_allocations_mvar": [
                list(map(text, x)) for x in edge_points
            ],
            "peak_interval_endpoint_whole_witness_maxima": endpoint_checks,
        }
    assert len(profiles) == 4
    return {
        "source_sha256": d["source_sha256"],
        "native_run": d["run_id"],
        "native_runner": d["runner"],
        "input_gzip_sha256": hashlib.sha256(blob).hexdigest(),
        "registered_witness_checks": d["checks"],
        "online_rows": len(mask),
        "online_generator_buses": len(groups),
        "multiple_online_unit_buses": sum(len(rows) > 1 for rows in groups.values()),
        "witness_groups": original_samples,
        "native_pf": profiles,
    }


def check_receipt(measured, archived, path="receipt", rounding=None):
    """Keep decimal-token measurements exact; permit roundoff in floating AC replay."""
    if type(measured) is not type(archived):
        raise ValueError(f"Data type changed at {path}")
    if isinstance(measured, dict):
        if set(measured) != set(archived):
            raise ValueError(f"Keys changed at {path}")
        for key in measured:
            check_receipt(measured[key], archived[key], f"{path}.{key}", rounding)
    elif isinstance(measured, list):
        if len(measured) != len(archived):
            raise ValueError(f"Length changed at {path}")
        for i, (left, right) in enumerate(zip(measured, archived, strict=True)):
            check_receipt(left, right, f"{path}[{i}]", rounding)
    elif measured != archived:
        if isinstance(measured, float) and math.isclose(
            measured, archived, rel_tol=1e-13, abs_tol=1e-12
        ):
            if rounding is not None:
                rounding.append((abs(measured - archived), path))
        else:
            raise ValueError(f"{path}: computed {measured!r}, archived {archived!r}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--write",
        type=Path,
        help="write a new receipt; otherwise compare with the published one",
    )
    args = p.parse_args()
    record = analyze(HERE.parent / "evidence.json.gz", HERE.parent / "endpoints.json")
    if args.write:
        with args.write.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(record, f, indent=2, allow_nan=False)
            f.write("\n")
    else:
        rounding = []
        check_receipt(
            record,
            json.loads((HERE / "allocation.json").read_bytes()),
            rounding=rounding,
        )
        if rounding:
            gap, path = max(rounding)
            print(
                f"Largest floating AC replay roundoff {gap:.5g} at {path}; {len(rounding)} fields."
            )
        print(
            "Verified all 99 active source rows, 33 bus groups, four native PF checks and fixed-total alternatives."
        )
