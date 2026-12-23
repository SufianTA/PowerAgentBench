"""Check the two-bus reduction against original two-port terminal equations."""
import cmath
import math
import unittest

from reduce import reduced_pv


class ReductionTests(unittest.TestCase):
    def test_incoming_and_outgoing_taps_with_bus_shunt(self):
        bus = [[10,3,0,0,0,0],[20,2,10,2,3,2],[30,1,0,0,0,0]]
        branch = [[10,20,.01,.1,.02,0,0,0,.97,4,1],
                  [20,30,.02,.15,.04,0,0,0,1.04,-3,1]]
        case = {"baseMVA":100,"bus":bus,"branch":branch,
                "gen":[[20,0,0,100,-100,1,100,1,100,0]]}
        volts = {10:cmath.rect(1.03,.12),20:cmath.rect(.99,-.03),30:cmath.rect(.96,-.09)}
        current = volts[20]*complex(3,2)/100
        for f,t,r,x,b,_,__,___,tap,shift,_status in branch:
            ratio = cmath.rect(tap,math.radians(shift))
            series = (volts[f]/ratio-volts[t])/complex(r,x)
            incoming = (series+volts[f]/ratio*.5j*b)/ratio.conjugate()
            outgoing = -series+volts[t]*.5j*b
            current += incoming if f==20 else outgoing
        expected = volts[20]*current.conjugate()*100+complex(10,2)
        state = {"bus_ids":list(volts),"vm_pu":[abs(v) for v in volts.values()],
                 "va_deg":[math.degrees(cmath.phase(v)) for v in volts.values()],
                 "generation_by_bus_mva":[[0,0],[expected.real,expected.imag],[0,0]]}
        eq,sol,report = reduced_pv(case,state,20)
        self.assertEqual(len(eq["bus"]),2)
        self.assertEqual(report["source_incident_rows"],[1,2])
        self.assertLess(abs(report["source_minus_reduced_q_mvar"]),1e-10)
        self.assertLess(abs(report["source_minus_reduced_p_mw"]),1e-10)
        self.assertEqual(sol["generation_by_bus_mva"][1],[expected.real-report["source_minus_reduced_p_mw"],
                                                           expected.imag-report["source_minus_reduced_q_mvar"]])

if __name__=="__main__":
    unittest.main()
