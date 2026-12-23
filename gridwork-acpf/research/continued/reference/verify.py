"""Recheck the complete native receipt and closed-form circuit predictions."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from inputs import LOADS, ORDERS, case_bytes, case_name


HERE = Path(__file__).resolve().parent
MATPOWER = "1a828c7af590714499284e36ee9c81273388c594"


def prediction(demand, limited):
    # V2 = a + jb; at fixed P2, b = X * P2 / Sbase. Positive a gives high voltage.
    b = 0.25 * 40 / 100
    a = math.sqrt(1.04 ** 2 - b ** 2)
    q_required = demand + 400 * (a * a + b * b - a)
    qg = min(45, max(-45, q_required)) if limited else q_required
    saturated = limited and abs(q_required - qg) > 1e-8
    if saturated:
        a = (1 + math.sqrt(1 - 4 * (b * b - (qg - demand) / 400))) / 2
    q_from, q_to = 400 * (1 - a), 400 * (a * a + b * b - a)
    return dict(vm=math.hypot(a, b), angle=math.degrees(math.atan2(b, a)),
                terminal=[-40, q_from, 40, q_to], q_a=qg / 9, q_b=8 * qg / 9,
                slack_q=q_from + 15, bus_type=1 if saturated else 2)


def verify(receipt):
    assert receipt["matpower_revision"] == MATPOWER and receipt["matpower_version"] == "8.1"
    assert receipt["base_mva"] == 100 and receipt["tolerance_pu"] == 1e-10
    assert receipt["iteration_cap"] == 50 and receipt["algorithm"] == "NR"
    assert receipt["bus_columns"] == ["source_bus","bus_type","pd_mw","qd_mvar","vm_pu","va_deg"]
    assert receipt["generator_columns"] == ["source_bus","pg_mw","qg_mvar","qmax_mvar","qmin_mvar","vg_pu","status"]
    assert receipt["terminal_columns"] == ["from_bus","to_bus","p_from_mw","q_from_mvar","p_to_mw","q_to_mvar"]
    measurements = {}
    for row in receipt["records"]:
        load, order, profile = row["q_demand_mvar"], row["order"], row["enforce_q_lims"]
        key = (load, order, profile)
        assert key not in measurements
        assert row["name"] == case_name(load, order)
        assert row["source_sha256"] == hashlib.sha256(case_bytes(load, order)).hexdigest()
        if not row["success"]:
            assert row["reason"]
            measurements[key] = {"state":"unavailable", "reason":row["reason"]}
            continue
        p = prediction(load, profile)
        buses, gens, terminal = row["bus"], row["gen"], row["terminal"]
        assert [bus[0] for bus in buses] == [1,2] and len(gens) == 3
        assert [bus[2:4] for bus in buses] == [[60,15],[0,load]]
        assert terminal[:2] == [1,2] and len(terminal) == 6
        assert [g[0] for g in gens] == [1,2,2]
        assert [g[3] for g in gens[1:]] == [5 if n == 'A' else 40 for n in order]
        assert all(g[6] == 1 for g in gens)
        by_unit = dict(zip(order, gens[1:]))
        assert all(math.isfinite(x) for a in buses + gens + [terminal] for x in a)
        gap_v = max(abs(buses[0][4] - 1), abs(buses[1][4] - p["vm"]))
        gap_ang = max(abs(buses[0][5]), abs(buses[1][5] - p["angle"]))
        actual_powers = terminal[2:] + [gens[0][1], gens[0][2], by_unit["A"][1],
                                         by_unit["A"][2], by_unit["B"][1], by_unit["B"][2]]
        expected_powers = p["terminal"] + [20, p["slack_q"], 15, p["q_a"], 25, p["q_b"]]
        gap_power = max(abs(x-y) for x,y in zip(actual_powers, expected_powers))
        within = gap_v <= 1e-8 and gap_ang <= 1e-7 and gap_power <= 1e-5 and buses[1][1] == p["bus_type"]
        measurements[key] = {"state":"within" if within else "different", "q_a":by_unit["A"][2],
                             "q_b":by_unit["B"][2], "vm_pu":buses[1][4], "angle_deg":buses[1][5],
                             "max_vm_difference_pu":gap_v, "max_angle_difference_deg":gap_ang,
                             "max_power_difference_mw_or_mvar":gap_power}
    assert set(measurements) == {(q,o,k) for q in LOADS for o in ORDERS for k in (0,1)}
    return measurements


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", nargs="?", type=Path, default=HERE/"native.json")
    args = parser.parse_args()
    checked = verify(json.loads(args.receipt.read_bytes()))
    for key, outcome in checked.items():
        print(*key, outcome)
    if any(result["state"] != "within" for result in checked.values()):
        raise SystemExit("A registered comparison was unavailable or differed from the circuit prediction.")
