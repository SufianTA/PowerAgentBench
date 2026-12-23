"""Portable regression for a native pandapower source checkout, with no lab helper imports."""
import copy
import unittest

import numpy as np
import pandapower as pp
from pandapower.converter.pypower.from_ppc import from_ppc


def model(kind,offline_first,offline_vg=1.055):
    gen=lambda bus,p,v,status: [bus,p,0,400,-400,v,100,status,500,-500]
    ref=gen(1,0,1.035,1)
    pv=gen(2,28,1.055,1)
    online=pv if kind=="pv" else ref
    offline=gen(online[0],7,offline_vg,0)
    colocated=[offline,online] if offline_first else [online,offline]
    gens=([ref]+colocated) if kind=="pv" else (colocated+[pv])
    return {"version":"2","baseMVA":100.,"bus":np.array([
        [1,3,0,0,0,0,1,1.035,0,110,1,1.1,.9],[2,2,8,5,0,0,1,1.055,0,110,1,1.1,.9],
        [3,1,65,38,0,0,1,1.,0,110,1,1.1,.9]],dtype=float),
        "gen":np.array(gens,dtype=float),
        "branch":np.array([[i,j,.02,x,.012,200,200,200,0,0,1,-360,360]
                           for i,j,x in ((1,2,.19),(2,3,.12),(1,3,.24))],dtype=float)}


class OnlineRepresentative(unittest.TestCase):
    def test_online_unit_keeps_role_and_source_rows(self):
        for kind,expected,bus in (("pv","gen",2),("ref","ext_grid",1)):
            solved=[]
            for offline_first in (False,True):
                with self.subTest(kind=kind,offline_first=offline_first):
                    c=model(kind,offline_first,1.19)
                    net=from_ppc(copy.deepcopy(c),f_hz=60,validate_conversion=False)
                    for i,g in enumerate(c["gen"]):
                        entry=net._from_ppc_lookups["gen"].loc[i]
                        element=net[str(entry.element_type)].loc[int(entry.element)]
                        self.assertEqual(int(element.bus),int(g[0]))
                        self.assertEqual(bool(element.in_service),bool(g[7]))
                        if int(g[0])==bus and g[7]:
                            self.assertEqual(str(entry.element_type),expected)
                            self.assertAlmostEqual(float(element.vm_pu),g[5])
                    pp.runpp(net,algorithm="nr",calculate_voltage_angles=True,init="flat",trafo_model="pi",
                             enforce_q_lims=False,numba=False,lightsim2grid=False,tolerance_mva=1e-9)
                    solved.append((net.res_bus.vm_pu.to_numpy().copy(),
                                   net.res_line.loc[:,["p_from_mw","q_from_mvar","p_to_mw","q_to_mvar"]].to_numpy().copy()))
            if len(solved)==2:
                for first,second in zip(*solved):
                    np.testing.assert_allclose(first,second,atol=1e-8,rtol=0)


if __name__=="__main__":
    unittest.main()
