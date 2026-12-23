"""Offline verifier for expanded native-source-panel receipts; standard library only."""
import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path


def read(path):
    return json.loads(path.read_bytes())


def digest(value):
    raw = json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def independent(case, state):
    volts = {bus: cmath.rect(m, math.radians(a)) for bus, m, a in
             zip(state["bus_ids"], state["vm_pu"], state["va_deg"], strict=True)}
    for b in case["branch"]:
        f, t, r, x, charging = b[:5]
        if not b[10]:
            yield [0., 0., 0., 0.]
            continue
        v, w = volts[f], volts[t]
        tap = cmath.rect(b[8] or 1., math.radians(b[9]))
        winding = v / tap
        current = (winding - w) / complex(r, x)
        source = case["baseMVA"] * winding * (current + 0.5j * charging * winding).conjugate()
        sink = case["baseMVA"] * w * (-current + 0.5j * charging * w).conjugate()
        yield [source.real, source.imag, sink.real, sink.imag]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_comparisons(summary, cases, states):
    for name, pairs in summary["comparisons"].items():
        for label, pair in pairs.items():
            a, b = label.split("_vs_")
            first = states.get((name, a))
            second = states.get((name, b))
            if first is None or second is None:
                require(pair is None, f"{name} {label}: comparison has an absent arm")
                continue
            require(first["bus_ids"] == second["bus_ids"], f"{name} {label}: bus identity")
            vm = [abs(x - y) for x, y in zip(first["vm_pu"], second["vm_pu"], strict=True)]
            require(max(vm) == pair["max_vm_pu"] and first["bus_ids"][vm.index(max(vm))] == pair["bus"],
                    f"{name} {label}: voltage extreme")
            case = cases[name]
            extremes = []
            for left, right, left2, right2 in zip(first["branch_from_mva"], first["branch_to_mva"],
                                                  second["branch_from_mva"], second["branch_to_mva"], strict=True):
                extremes.append(max(abs(x-y) for x,y in zip(left + right, left2 + right2, strict=True)))
            require(max(extremes) == pair["terminal"]["abs_delta"], f"{name} {label}: terminal extreme")
            eligible = summary["cases"][name]["rows"]["eligible"]
            if eligible:
                require(max(extremes[i-1] for i in eligible) == pair["eligible_terminal"]["abs_delta"],
                        f"{name} {label}: eligible-terminal extreme")
            else:
                require(pair["eligible_terminal"] is None, f"{name} {label}: empty eligible stratum")
            witness = pair["terminal"]
            i = witness["row"] - 1
            col = int(witness["component"] == "Q")
            side = int(witness["side"] == "to")
            key = "branch_" + witness["side"] + "_mva"
            require(first[key][i][col] == witness["reference"] and second[key][i][col] == witness["reported"]
                    and case["branch"][i][side] == witness["bus"], f"{name} {label}: witness identity")


def verify_bounds(ledger, source, primary):
    diagnostic = read(ledger / "bound_controls" / "summary.json")
    require(diagnostic["source_sha256"] == digest(source), "Control source binding")
    require([r["control"] for r in diagnostic["cells"]] == ["bounded_q", "bounded_pmax"],
            "Missing or duplicated generator controls")
    for row in diagnostic["cells"]:
        folder = ledger / "bound_controls" / row["control"]
        state = read(folder / "case59-tap_only-state.json")
        receipt = read(folder / "case59-tap_only-receipt.json")
        tables = read(folder / "case59-tap_only-tables.json")
        request = {"case": source, "solution": state, "profile": "basic", "tolerance": 1e-6}
        require(receipt["request_sha256"] == row["request_sha256"] == digest(request),
                "Bound intervention audit receipt")
        for key, counts in row["native_q"].items():
            col = tables[key]["columns"].index("q_mvar")
            missing = [i for i, r in zip(tables[key]["index"], tables[key]["data"], strict=True) if r[col] is None]
            require(missing == counts["missing_native_indices"] and counts["finite"] == counts["total"] - len(missing),
                    "Native Q table counts")
        vm = max(abs(x-y) for x,y in zip(primary["vm_pu"], state["vm_pu"], strict=True))
        tm = max(abs(x-y) for k in ("branch_from_mva", "branch_to_mva")
                 for p, q in zip(primary[k], state[k], strict=True) for x,y in zip(p, q, strict=True))
        require(vm == row["comparison"]["max_vm_pu"] and tm == row["comparison"]["terminal"]["abs_delta"],
                "Bound intervention voltage and terminal comparison")
    print("2 bound controls matched original-source requests, native Q table counts and paired numerical extremes")


def verify(ledger):
    summary = read(ledger / "summary.json")
    panel_file = "source_panel.txt" if summary.get("pandapower_initialization") == "source" else "panel.txt"
    panel = Path(__file__).with_name(panel_file).read_text().split()
    arms = ["matpower", "stock", "tap_only"]
    require(summary["panel"] == panel, "Panel order differs from registration")
    require([(r["case"], r["arm"]) for r in summary["rows"]] ==
            [(c, a) for c in panel for a in arms], "Missing or duplicated study cells")
    total = checked = 0
    cases, states = {}, {}
    largest = 0.
    for row in summary["rows"]:
        name, arm = row["case"], row["arm"]
        stem = f"{name}-{arm}"
        if row["status"] != "assessed":
            require(row.get("reason"), f"{stem}: missing reason for no admission")
            continue
        case = read(ledger / (name + "-source.json"))
        state = read(ledger / (stem + "-state.json"))
        cases[name] = case
        states[(name, arm)] = state
        require(summary["cases"][name]["case_sha256"] == digest(case), stem + ": source hash")
        receipt = read(ledger / (stem + "-receipt.json"))
        request = {"case": case, "solution": state, "profile": "basic", "tolerance": 1e-6}
        require(row["request_sha256"] == receipt["request_sha256"] == digest(request), stem + ": request hash")
        require(row["decision"] == receipt["decision"], stem + ": decision")
        matrix = read(ledger / (stem + "-source-terminals.json"))["source"]
        above = []
        residuals = []
        for i, (direct, sparse, left, right) in enumerate(zip(
                independent(case, state), matrix, state["branch_from_mva"], state["branch_to_mva"], strict=True), 1):
            diff = max(abs(a - b) for a, b in zip(direct, sparse, strict=True))
            require(diff < 1e-6, f"{stem}: scalar and sparse reconstruction differ on row {i} by {diff}")
            largest = max(largest, diff)
            residuals.append(max(abs(a - b) for a, b in zip(sparse, left + right, strict=True)))
            if residuals[-1] > case["baseMVA"] * 1e-6:
                above.append(i)
            total += 4
        require(above == row["branch_rows_over_threshold"], stem + ": threshold classification")
        require(max(residuals) == row["worst_source"]["abs_delta"], stem + ": maximum residual")
        checked += 1
    verify_comparisons(summary, cases, states)
    if (ledger / "bound_controls" / "summary.json").exists():
        verify_bounds(ledger, cases["case59"], states[("case59", "tap_only")])
    print(f"{len(summary['rows'])} ledger rows; {checked} bound HTTP receipts; "
          f"{total} terminal components checked; max scalar/sparse gap {largest:.12g} MW or MVAr")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    verify(parser.parse_args().ledger)
