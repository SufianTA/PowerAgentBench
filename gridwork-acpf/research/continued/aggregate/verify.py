"""Rebuild the paired endpoint report from two independent native receipts."""
import argparse
import json
import math
from pathlib import Path


HERE = Path(__file__).resolve().parent
LIMITS = {"voltage_pu": 1e-8, "angle_degrees": 1e-6, "terminal_mw_or_mvar": 1e-5,
          "unit_q_mvar": 1e-5, "bus_q_mvar": 1e-5, "unit_p_mw": 1e-5}


def compare(physical, allocation, expected):
    pv, angle, terminal = physical
    p, q = allocation
    return {"voltage_pu": abs(pv-expected["vm_pu"]), "angle_degrees": abs(angle-expected["va_deg"]),
            "terminal_mw_or_mvar": max(abs(a-b) for a,b in zip(terminal, expected["terminal"], strict=True)),
            "unit_q_mvar": max(abs(q[k]-expected["q_by_unit"][k]) for k in "AB"),
            "bus_q_mvar": abs(sum(q.values())-expected["total_q"]),
            "unit_p_mw": max(abs(p[k]-v) for k,v in zip("AB",[15,25]))}


def read_report(native, matpower, arms=("stock", "equivalent")):
    reference = {(r["name"],bool(r["enforce_q_lims"])): r for r in matpower["records"]}
    rows = native["rows"]
    keys = {(r["load"],r["order"],r["limits"],r["arm"]) for r in rows}
    expected_keys = {(d,o,l,a) for d in (0,30,-40,-80) for o in ("AB","BA") for l in (False,True)
                     for a in arms}
    if keys != expected_keys or len(rows) != 32 or len(reference) != 16 or len(matpower["records"]) != 16:
        raise ValueError("incomplete or duplicated registered outcomes")
    outcomes = []
    for r in rows:
        ref = reference[(r["name"],r["limits"])]
        if r["case_sha256"] != ref["source_sha256"] or r["order"] != ref["order"] or r["load"] != ref["q_demand_mvar"]:
            raise ValueError("native references use different source data")
        record = {key:r[key] for key in ("name","arm","limits","status","order","load")}
        if r["status"] != "solved" or not ref["success"]:
            record.update(status="unassessed", reason=r.get("reason","missing MATPOWER reference"))
        else:
            v = r["actual"]
            gen = {k:g for k,g in zip(r["order"],ref["gen"][1:], strict=True)}
            pq = ({k:g[1] for k,g in gen.items()}, {k:g[2] for k,g in gen.items()})
            expected = {"vm_pu":ref["bus"][1][4], "va_deg":ref["bus"][1][5],
                        "terminal":ref["terminal"][2:], "q_by_unit":pq[1], "total_q":sum(pq[1].values())}
            phys = (v["vm_pu"],v["va_deg"],v["terminal"])
            allocation = (v["p_by_unit"],v["q_by_unit"])
            record["against_matpower"] = compare(phys,allocation,expected)
            record["against_equations"] = compare(phys,allocation,r["expected"])
            for dataset in (record["against_matpower"], record["against_equations"]):
                if not all(math.isfinite(x) for x in dataset.values()):
                    raise ValueError("nonfinite endpoint")
            delta = record["against_matpower"]
            record["network_pass"] = all(delta[k] <= LIMITS[k] for k in ("voltage_pu","angle_degrees","terminal_mw_or_mvar","bus_q_mvar"))
            record["unit_pass"] = all(delta[k] <= LIMITS[k] for k in ("unit_p_mw","unit_q_mvar"))
        outcomes.append(record)
    return {"tolerances":LIMITS, "outcomes":outcomes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, default=HERE/"native.json")
    parser.add_argument("--reference", type=Path, default=HERE.parent/"reference/native.json")
    args = parser.parse_args()
    print(json.dumps(read_report(json.loads(args.native.read_bytes()),json.loads(args.reference.read_bytes())), indent=2))
