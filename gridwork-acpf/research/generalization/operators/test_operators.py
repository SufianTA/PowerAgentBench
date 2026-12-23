import copy
import random
import unittest

from controls import example,fixture
from operators import Unsupported,assess,currents,make_plan,model,observations,probes


class OperatorTests(unittest.TestCase):
    def test_mechanism_controls(self):
        _,_,r=example()
        self.assertEqual(r["identity"]["status"],"within_tolerance")
        ex=r["parallel_series_exchange"]
        self.assertEqual(ex["mismatched_rows"],2)
        self.assertEqual(ex["flat_probe_mismatched_rows"],0)
        self.assertLess(ex["aggregate_branch_nodal_error_pu"],1e-12)
        self.assertAlmostEqual(ex["peak_coefficient_error_pu"],5.)
        self.assertEqual(r["voltage_dependent"]["status"],"outside_linear_model")
        self.assertIsNone(r["voltage_dependent"]["estimated_max_terminal_bound_mva"])

    def test_reordered_records_and_negative_controls(self):
        c,obs,_=example()
        for p in obs["probes"]:
            p["currents_pu"].reverse()
        self.assertEqual(assess(c,obs)[0]["mismatched_rows"],2)
        for mode in ("id","missing","flip","nonfinite","wrong-plan","duplicate"):
            data=copy.deepcopy(obs)
            part=data["probes"][0]["currents_pu"]
            if mode=="id": data["probes"][0]["id"]=2
            if mode=="missing": part.pop()
            if mode=="flip": part[0][1:3]=part[0][1:3][::-1]
            if mode=="nonfinite": part[0][3][0]=float("nan")
            if mode=="wrong-plan": data["plan_sha256"]="unknown"
            if mode=="duplicate": part[1]=part[0]
            with self.subTest(mode=mode),self.assertRaises(Unsupported):
                assess(c,data)

    def test_clique_and_arbitrary_nonreciprocal_stamps(self):
        c=fixture()
        c["bus"]=[[*r] for r in ([i,1,0,0,0,0,1,1,0,110,1,1.1,.9] for i in range(1,15))]
        c["branch"]=[[i,j,*c["branch"][0][2:]] for i in range(1,15) for j in range(1,i)]
        ids,g,rows=model(c);k,vs=probes(ids,g)
        self.assertEqual(k,14)
        rng=random.Random(1873)
        gen=lambda:complex(rng.uniform(-5.,5.),rng.uniform(-5.,5.))
        changed=[(f,t,tuple(gen() for _ in range(4))) for f,t,_ in rows]
        obs=observations(make_plan(c),[currents(changed,v) for v in vs])
        report,found=assess(c,obs)
        for truth,fit in zip(changed,found):
            self.assertLess(max(abs(x-y) for x,y in zip(truth[2],fit[2])),1e-13)
        bound=report["estimated_max_terminal_bound_mva"]
        for _ in range(10):
            v={i:1.1*complex(rng.uniform(-.7,.7),rng.uniform(-.7,.7)) for i in ids}
            for (f,t,_),orig,alt in zip(rows,currents(rows,v),currents(changed,v)):
                for bus,i,j in zip((f,t),orig,alt):
                    self.assertLessEqual(c["baseMVA"]*abs(v[bus])*abs(i-j),bound+1e-10)

    def test_offline_row_is_identifiable(self):
        c=fixture()
        c["branch"][0][10]=0
        ids,g,rows=model(c);_,vs=probes(ids,g)
        active=model(fixture())[2]
        obs=observations(make_plan(c),[currents(active,v) for v in vs])
        self.assertEqual(assess(c,obs)[0]["witness"]["row"],1)

    def test_unsupported_models(self):
        c=fixture()
        for edit in ("self","extension","isolated","zero-z"):
            case=copy.deepcopy(c)
            if edit=="self":case["branch"][0][1]=17
            if edit=="extension":case["dcline"]=[]
            if edit=="isolated":case["bus"][0][1]=4
            if edit=="zero-z":case["branch"][0][3]=0
            with self.subTest(edit=edit),self.assertRaises(Unsupported):
                make_plan(case)


if __name__=="__main__":
    unittest.main()
