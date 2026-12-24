"""Regression checks through the converter's public API on its own solved fixture."""

from itertools import permutations
from pathlib import Path

import numpy as np
import pytest

from pandapower.converter.pypower import from_ppc, validate_from_ppc
from pandapower.file_io import from_json
from pandapower.pypower.idx_gen import GEN_BUS, GEN_STATUS, VG
from pandapower.run import runpp


def source_case():
    path = Path(__file__).parent / "ppc_testgrids" / "case14.json"
    return from_json(str(path), convert=False)


def solved():
    ppc = source_case()
    net = from_ppc(ppc, f_hz=60)
    runpp(net, trafo_model="pi", numba=False, tolerance_mva=1e-10)
    limits = dict(bus_vm_pu=1e-6, bus_va_degree=1e-5, branch_p_mw=1e-3,
                  branch_q_mvar=1e-3, gen_p_mw=1e-3, gen_q_mvar=1e-3)
    assert validate_from_ppc(ppc, net, limits)
    return ppc, net, limits


@pytest.mark.parametrize("quantity", ["p_mw", "q_mvar"])
def test_non_slack_solved_generation(quantity):
    ppc, net, limits = solved()
    row = net.gen.index[0]
    assert net.gen.at[row, "bus"] not in net.ext_grid.bus.to_numpy()
    net.res_gen.at[row, quantity] += 1.0
    assert not validate_from_ppc(ppc, net, limits)


@pytest.mark.parametrize("quantity,field", [("branch_p_mw", "p_to_mw"), ("branch_q_mvar", "q_to_mvar")])
def test_receiving_terminal_public_validation(quantity, field):
    ppc, net, limits = solved()
    row = net.line.index[0]
    original = net.res_line.at[row, field]
    limits[quantity] = 1.0
    # A near-limit error in this field must survive tighter tolerances for other units.
    net.res_line.at[row, field] = original + 0.5
    assert validate_from_ppc(ppc, net, limits)
    net.res_line.at[row, field] = original + 2.0
    assert not validate_from_ppc(ppc, net, limits)
    limits[quantity] = None
    assert validate_from_ppc(ppc, net, limits)


@pytest.mark.parametrize("bus", [1, 2], ids=["reference", "pv"])
@pytest.mark.parametrize("order", list(permutations(("offline", "low", "high"))))
def test_competing_online_targets_keep_first_online_source(bus, order):
    ppc = source_case()
    rows = ppc["gen"]
    row = rows[rows[:, GEN_BUS] == bus][0]
    sources = {name: row.copy() for name in order}
    for name, target in [("offline", 1.19), ("low", 1.02), ("high", 1.06)]:
        sources[name][VG] = target
        sources[name][GEN_STATUS] = int(name != "offline")
    rest = rows[rows[:, GEN_BUS] != bus]
    ppc["gen"] = np.vstack([*(sources[name] for name in order), rest])
    # These optional arrays describe the original generator rows.
    for key in ("gencost", "gen_name"):
        ppc.pop(key, None)
    net = from_ppc(ppc, f_hz=60)
    mapping = net._from_ppc_lookups["gen"]
    selected = next(name for name in order if name != "offline")
    for source_index, name in enumerate(order):
        mapped = mapping.iloc[source_index]
        element = net[mapped.element_type].loc[mapped.element]
        assert bool(element.in_service) == (name != "offline")
        if name == selected:
            assert mapped.element_type == ("ext_grid" if bus == 1 else "gen")
            assert element.vm_pu == sources[name][VG]
        else:
            assert mapped.element_type == "sgen"
