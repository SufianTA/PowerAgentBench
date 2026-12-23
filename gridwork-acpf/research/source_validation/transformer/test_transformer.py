"""Circuit-law regressions for the fixed-topology MATPOWER transformer adapter."""

import cmath
from copy import deepcopy
from itertools import product
import math
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from transformer import include_meters, install, prepare


def bus(identifier, kv):
    return [identifier, 1, 0, 0, 0, 0, 1, 1., 0, kv, 1, 1.1, .9]


def branch(f, t, tap, shift, charging, online=1):
    return [f, t, .019, .147, charging, 85., 90., 100., tap, shift, online, -31., 68.]


def case(rows, nominal=(33., 132.)):
    return {"version": "2", "baseMVA": 85., "bus": [bus(43, nominal[0]), bus(7, nominal[1])],
            "gen": [], "branch": rows}


def circuit_powers(row, voltage, base):
    """Reflect currents through an ideal transformer, with a pi circuit on its secondary."""
    if not row[10]:
        return 0j, 0j
    vf, vt = (voltage[k] for k in row[:2])
    turns = cmath.rect(row[8] or 1., math.radians(row[9]))
    secondary = vf / turns
    series = (secondary - vt) / complex(row[2], row[3])
    half_shunt = 0.5j * row[4]
    i_from = (series + half_shunt * secondary) / turns.conjugate()
    i_to = -series + half_shunt * vt
    return base * vf * i_from.conjugate(), base * vt * i_to.conjugate()


def series_state(original, converted, voltage):
    """Put native series-terminal powers in original row and terminal order by bus ID."""
    state = {"converged": True, "branch_from_mva": [], "branch_to_mva": []}
    for source, row in zip(original["branch"], converted["branch"], strict=True):
        powers = dict(zip(row[:2], circuit_powers(row, voltage, original["baseMVA"]), strict=True))
        for side, bus_id in zip(("from", "to"), source[:2], strict=True):
            power = powers[bus_id]
            state[f"branch_{side}_mva"].append([power.real, power.imag])
    return state


class TransformerPhysics(unittest.TestCase):
    def test_terminal_equivalence_at_independent_voltage_states(self):
        # Two independent phasor pairs also identify the linear two-port currents uniquely.
        voltages = ({43: cmath.rect(.91, .42), 7: cmath.rect(1.07, -.19)},
                    {43: cmath.rect(1.09, -.57), 7: cmath.rect(.96, .11)})
        factors = product(((33., 132.), (132., 33.), (33., 33.)),
                          (0., .89, 1., 1.17), (-23., 0., 17.), (-.073, 0., .115))
        for nominal, tap, shift, charging in factors:
            with self.subTest(nominal=nominal, tap=tap, shift=shift, charging=charging):
                source = case([branch(43, 7, tap, shift, charging)], nominal)
                untouched = deepcopy(source)
                converted, plan = prepare(source)
                self.assertEqual(source, untouched)
                is_trafo = tap not in (0., 1.) or shift != 0.
                reversed_ = is_trafo and nominal[0] < nominal[1]
                self.assertEqual(plan['flipped_rows'], [1] if reversed_ else [])
                self.assertEqual(len(plan['shunts']), 2 if is_trafo and charging else 0)
                if not is_trafo:
                    self.assertEqual(converted['branch'], source['branch'])
                expected_limits = [-68., 31.] if reversed_ else [-31., 68.]
                self.assertEqual(converted['branch'][0][11:13], expected_limits)
                self.assertEqual(converted['branch'][0][5:8], [85., 90., 100.])
                for voltage in voltages:
                    measured = series_state(source, converted, voltage)
                    for shunt in plan['shunts']:
                        q = shunt['q_mvar_at_1pu'] * abs(voltage[shunt['bus']]) ** 2
                        measured[f"branch_{shunt['side']}_mva"][0][1] += q
                    original = circuit_powers(source['branch'][0], voltage, source['baseMVA'])
                    for side, expected in zip(('from', 'to'), original, strict=True):
                        actual = complex(*measured[f'branch_{side}_mva'][0])
                        self.assertLess(abs(expected - actual), 1e-10)

    def test_parallel_row_order_and_offline_source_status(self):
        source = case([branch(43, 7, .94, 11., .13, online=0),
                       branch(7, 43, 1.08, -15., -.07),
                       branch(43, 7, .94, 11., .13),
                       branch(43, 7, 0., 0., .1)])
        converted, plan = prepare(source)
        self.assertEqual(converted['branch'][0], source['branch'][0])
        self.assertEqual(converted['branch'][3], source['branch'][3])
        self.assertEqual(plan['flipped_rows'], [3])
        placements = [(m['row'], m['side'], m['bus']) for m in plan['shunts']]
        self.assertCountEqual(placements, [(2, 'from', 7), (2, 'to', 43),
                                           (3, 'from', 43), (3, 'to', 7)])


class Row(dict):
    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc


class Table(dict):
    """Row and scalar access used by the adapter, without pandas or pandapower."""

    @property
    def loc(self):
        return self

    @property
    def at(self):
        return self

    def __getitem__(self, key):
        if isinstance(key, tuple):
            row, field = key
            return super().__getitem__(row)[field]
        return super().__getitem__(key)


def create_shunt(net, **fields):
    index = max(net.shunt, default=19) + 3
    net.shunt[index] = Row(fields, step=1, in_service=True, step_dependency_table=False)
    return index


class MeterProjection(unittest.TestCase):
    def setUp(self):
        source = case([branch(43, 7, .97, 5., -.07, online=0),
                       branch(7, 43, 1.11, -20., .06),
                       branch(43, 7, .94, 16., -.09)])
        converted, self.plan = prepare(source)
        voltage = {7: cmath.rect(.93, -.29), 43: cmath.rect(1.08, .18)}
        self.state = series_state(source, converted, voltage)
        self.expected = [circuit_powers(s, voltage, source['baseMVA']) for s in source['branch']]
        lookup = Table()
        net = self.net = Row(converged=True, shunt=Table(), res_shunt=Table(),
                             trafo=Table(), res_trafo=Table(), bus=Table(),
                             _from_ppc_lookups={'branch': lookup})
        for b in source['bus']:
            net.bus[b[0]] = Row(vn_kv=b[9], in_service=True)
        for i, row in enumerate(converted['branch']):
            native_id = (43, 5, 28)[i]
            lookup[i] = Row(element=native_id, element_type='trafo')
            net.trafo[native_id] = Row(hv_bus=7, lv_bus=43, in_service=bool(row[10]))
            native_powers = dict(zip(row[:2], circuit_powers(row, voltage, source['baseMVA']), strict=True))
            high, low = native_powers[7], native_powers[43]
            net.res_trafo[native_id] = Row(p_hv_mw=high.real, q_hv_mvar=high.imag,
                                           p_lv_mw=low.real, q_lv_mvar=low.imag)
        self.uninstalled = deepcopy(net)
        self.pp = SimpleNamespace(create_shunt=create_shunt)
        with patch.dict('sys.modules', pandapower=self.pp):
            self.meters = install(net, self.plan)
        for i, shunt in net.shunt.items():
            net.res_shunt[i] = Row(p_mw=0., q_mvar=shunt.q_mvar * abs(voltage[shunt.bus]) ** 2)

    def test_restore_individual_native_meters_in_original_order(self):
        before = deepcopy(self.state)
        restored, observations = include_meters(self.net, self.state, self.meters[::-1])
        self.assertEqual(self.state, before)
        self.assertEqual(len(observations), 4)
        for row, ends in enumerate(self.expected):
            for side, expected in zip(('from', 'to'), ends, strict=True):
                actual = complex(*restored[f'branch_{side}_mva'][row])
                self.assertLess(abs(actual - expected), 1e-10)
        for read in observations:
            self.assertEqual(read['native_q_mvar'], self.net.res_shunt.at[read['index'], 'q_mvar'])
        with self.assertRaises(ValueError):
            include_meters(self.net, restored, self.meters)

    def test_partial_duplicate_or_changed_meter_identity(self):
        wrong_row = [{**self.meters[0], 'row': 0}, *self.meters[1:]]
        wrong_side = [{**self.meters[0], 'side': 'to'}, *self.meters[1:]]
        for wrong in ([], self.meters[:-1], [*self.meters, self.meters[0]], wrong_row, wrong_side):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                include_meters(self.net, self.state, wrong)
        with patch.dict('sys.modules', pandapower=self.pp), self.assertRaises(ValueError):
            install(self.net, self.plan)
        self.assertEqual(len(self.net.shunt), 4)

    def test_partial_install_requires_fresh_net(self):
        net = self.uninstalled

        def fail_after_first_shunt(net, **fields):
            if net.shunt:
                raise RuntimeError('simulated native creation failure')
            return create_shunt(net, **fields)

        pp = SimpleNamespace(create_shunt=fail_after_first_shunt)
        with patch.dict('sys.modules', pandapower=pp), self.assertRaises(RuntimeError):
            install(net, self.plan)
        with patch.dict('sys.modules', pandapower=self.pp), self.assertRaises(ValueError):
            install(net, self.plan)
        with self.assertRaises(ValueError):
            include_meters(net, self.state, [])
        self.assertEqual(len(net.shunt), 1)

    def test_parallel_native_lookup_swap_after_install(self):
        # Simulate a fresh projection that trusts the changed lookup. Both devices have
        # the same endpoints, and their readings agree with this freshly projected state.
        lookup = self.net._from_ppc_lookups['branch']
        lookup[1], lookup[2] = lookup[2], lookup[1]
        state = deepcopy(self.state)
        for row, terminal_order in ((1, ('hv', 'lv')), (2, ('lv', 'hv'))):
            values = self.net.res_trafo[lookup[row].element]
            for side, native_side in zip(('from', 'to'), terminal_order, strict=True):
                state[f'branch_{side}_mva'][row] = [values[f'p_{native_side}_mw'],
                                                     values[f'q_{native_side}_mvar']]
        with self.assertRaises(ValueError):
            include_meters(self.net, state, self.meters)

    def test_changed_shunt_or_unavailable_meter_result(self):
        idx = self.meters[0]['index']
        changes = {'bus': 43, 'p_mw': .14, 'q_mvar': .28, 'step': 2, 'vn_kv': 11.,
                   'name': 'other', 'in_service': False, 'step_dependency_table': True}
        for field, value in changes.items():
            with self.subTest(field=field):
                net = deepcopy(self.net)
                net.shunt[idx][field] = value
                with self.assertRaises(ValueError):
                    include_meters(net, self.state, self.meters)
        self.net.res_shunt[idx]['q_mvar'] = math.nan
        with self.assertRaises(ValueError):
            include_meters(self.net, self.state, self.meters)

    def test_wrong_native_projection_and_changed_topology(self):
        stale = deepcopy(self.state)
        stale['branch_from_mva'][1][0] += .25
        for bad in (stale, {**self.state, 'converged': False},
                    {**self.state, 'branch_to_mva': self.state['branch_to_mva'][:-1]}):
            with self.subTest(state=bad), self.assertRaises(ValueError):
                include_meters(self.net, bad, self.meters)
        changes = [('trafo', 5, 'hv_bus', 91), ('trafo', 5, 'in_service', False),
                   ('branch', 1, 'element_type', 'line')]
        for table, idx, field, value in changes:
            net = deepcopy(self.net)
            group = net._from_ppc_lookups if table == 'branch' else net
            group[table][idx][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                include_meters(net, self.state, self.meters)


if __name__ == '__main__':
    unittest.main()
