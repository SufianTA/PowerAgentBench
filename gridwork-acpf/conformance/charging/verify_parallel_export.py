"""Check source projection with the compiled Rust writer's actual parallel-transformer map."""
import cmath
import json
import math
from pathlib import Path

from source_terminal_flows import ownership_from_powerio_id_map, source_terminal_flows


DIRECTORY = Path(__file__).resolve().parent


def verify():
    id_map = json.loads((DIRECTORY / "parallel-transformer-map.json").read_text())
    # Per-unit impedances and circuit charging from the upstream Rust writer fixture.
    base = 100.
    series_y = 1 / complex(.01, .1)
    b_total = {"tx-east": .12, "tx-west": .08}
    # Analytical test states, chosen independently of the converter. There is no PF solve here.
    voltage = {0: cmath.rect(1.03, math.radians(30)), 1: cmath.rect(.99, math.radians(24))}
    vf, vt = voltage[0], voltage[1]
    series_current = series_y * (vf - vt)
    from_series = base * vf * series_current.conjugate()
    to_series = -base * vt * series_current.conjugate()

    expected = {}
    branches = []
    for circuit_id, b in b_total.items():
        currents = (series_current + .5j*b*vf, -series_current + .5j*b*vt)
        expected[circuit_id] = (base*vf*currents[0].conjugate(), base*vt*currents[1].conjugate())
        branches.append(dict(circuit_id=circuit_id,from_bus=0,to_bus=1,p_from_mw=from_series.real,
                             q_from_mvar=from_series.imag,p_to_mw=to_series.real,q_to_mvar=to_series.imag))
    # Actual emitted nominal shunt rows asserted in the pinned Rust writer test.
    # Evaluate each row's V² dependence at these prescribed phasors.
    shunts = []
    for index, (bus, q_nominal) in enumerate(((0,-2.5),(0,-6.),(1,-6.),(0,-4.),(1,-4.))):
        shunts.append(dict(shunt_id=f"shunt:{index}",native_index=index,bus=bus,p_mw=0.,
                           q_mvar=q_nominal*abs(voltage[bus])**2,
                           kind="physical" if index == 0 else "conversion_generated"))
    owners = ownership_from_powerio_id_map(id_map)
    result = source_terminal_flows(branches, shunts, owners)
    if result["retained_physical_shunts"] != [shunts[0]]:
        raise AssertionError("physical shunt was reattributed")

    def error(circuits):
        components = []
        for row in circuits:
            for end, target in zip(("from","to"), expected[row["circuit_id"]]):
                components.extend([abs(row[f"p_{end}_mw"] - target.real),
                                   abs(row[f"q_{end}_mvar"] - target.imag)])
        return max(components)

    raw_error = error(branches)
    final_error = error(result["source_branches"])
    # Both endpoints are shared. Map every shunt to the opposite circuit to
    # check that the source oracle detects a plausible but wrong label.
    other = {"tx-east":"tx-west","tx-west":"tx-east"}
    swapped = [dict(o,circuit_id=other[o["circuit_id"]]) for o in owners]
    swapped_error = error(source_terminal_flows(branches,shunts,swapped)["source_branches"])
    if not (raw_error > 6. and final_error < 1e-10 and swapped_error > 2.):
        raise AssertionError(f"source-circuit terminal errors: {raw_error}, {final_error}, {swapped_error}")
    return {
        "schema":"gridwork-source-terminal-projection-receipt-v1",
        "powerio_revision":"deaec0de574e1418d7ea8095fd72654ad1b85e11",
        "emitted_map_run":"https://github.com/SufianTA/PowerAgentBench/actions/runs/51265862556",
        "emitted_map":id_map, "base_mva":base,
        "prescribed_voltage_pu_degrees":{"0":[1.03,30.],"1":[.99,24.]},
        "power_input_method":"Analytical series flows and solved V-squared shunt powers at prescribed phasors",
        "reference_method":"Original circuit pi terminal current evaluated directly",
        "worst_terminal_component_mw_or_mvar":{"native":raw_error,"projected":final_error,"swapped_owners":swapped_error},
        "projection":result,
    }


if __name__ == "__main__":
    print(json.dumps(verify(),allow_nan=False,indent=2))
