import copy
import json
import math
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from decompose import Unavailable, decompose


def branch(i, j, r=.01, x=.11, b=.023, tap=0, shift=0, on=1):
    return [i,j,r,x,b,0,0,0,tap,shift,on,-360,360]


def source():
    return {"version":"2", "baseMVA":100, "bus":[[i,t,0,0,0,0,1,1,0,110,1,1.1,.9] for i,t in ((19,3),(4,1),(73,1))],
            "branch":[branch(19,4,tap=1.075,shift=14),branch(4,19,x=.27,shift=-19),
                      branch(4,73,r=0,x=.07),branch(73,19,r=0,x=0,on=0)]}


def polar_state(case, voltages, degrees):
    ids = [row[0] for row in case["bus"]]
    data = {"converged": True, "bus_ids":ids, "vm_pu":voltages, "va_deg":degrees,
            "branch_from_mva":[], "branch_to_mva":[]}
    for row in case["branch"]:
        i, j = map(ids.index, row[:2])
        r,x,b=row[2:5]; t,shift,on=row[8:11]
        if on:
            t = t or 1.0
            g, s = r/(r*r+x*x), -x/(r*r+x*x)
            a, c = voltages[i]/t, voltages[j]
            d = math.radians(degrees[i]-degrees[j]-shift)
            co, si = math.cos(d), math.sin(d)
            f = (g*a*a-a*c*(g*co+s*si), -(s+b/2)*a*a-a*c*(g*si-s*co))
            e = (g*c*c-a*c*(g*co-s*si), -(s+b/2)*c*c+a*c*(g*si+s*co))
        else:
            f=e=(0.,0.)
        for side, values in (("from",f),("to",e)):
            data["branch_"+side+"_mva"].append([v*case["baseMVA"] for v in values])
    return data


class Attribution(unittest.TestCase):
    def setUp(self):
        self.case = source()
        self.a = polar_state(self.case, [1.,.97,1.012],[8,-2,19])
        self.b = polar_state(self.case, [1.04,.98,1.01],[-2,14,-5])

    def test_pure_state_and_scalar_independent_reference(self):
        res = decompose(self.case,self.a,self.b,rows=True)
        self.assertEqual(res["components"],16)
        self.assertGreater(res["max_abs"]["state_term"],10)
        for row in res["component_rows"]:
            self.assertAlmostEqual(row["reported_gap"],row["state_term"],places=9)
            for k in ("left_export_residual","right_export_residual","closure_error"):
                self.assertLess(abs(row[k]),1e-10)

    def test_pure_export_and_threshold_and_units(self):
        state=copy.deepcopy(self.a)
        state["branch_to_mva"][1][1]-=2.5
        res=decompose(self.case,self.a,state)
        self.assertEqual((res["peak"]["row"],res["peak"]["side"],res["peak"]["unit"]),(2,"to","MVAr"))
        self.assertAlmostEqual(res["peak"]["reported_gap"],2.5)
        self.assertAlmostEqual(res["peak"]["right_export_residual"],-2.5)
        self.assertEqual(res["max_abs"]["state_term"],0)
        self.assertEqual(res["counts_above_threshold"]["right_export_residual"],1)

    def test_cancellation(self):
        altered=copy.deepcopy(self.b)
        for k in ("branch_from_mva","branch_to_mva"):
            altered[k]=self.a[k]
        res=decompose(self.case,self.a,altered)
        self.assertEqual(res["max_abs"]["reported_gap"],0)
        self.assertGreater(res["max_abs"]["right_export_residual"],10)
        self.assertLess(res["max_abs"]["closure_error"],1e-10)

    def test_gauge_and_id_order(self):
        state=copy.deepcopy(self.a)
        for key in ("bus_ids","va_deg","vm_pu"):
            state[key].reverse()
        state["va_deg"] = [v+147 for v in state["va_deg"]]
        self.assertLess(decompose(self.case,self.a,state)["max_abs"]["state_term"],1e-10)

    def test_offline_export_is_detectable(self):
        state=copy.deepcopy(self.a)
        state["branch_from_mva"][3][0]=3.7
        p=decompose(self.case,state,self.a)["peak"]
        self.assertEqual((p["row"],p["unit"],p["left_export_residual"]),(4,"MW",3.7))

    def test_isolated_bus_and_explicitly_offline_branch(self):
        c=copy.deepcopy(self.case)
        c["bus"][2][1]=4
        with self.assertRaisesRegex(Unavailable,"type-4"):
            decompose(c,self.a,self.b)
        c["branch"][2][10]=0
        a=polar_state(c,[1.,.98,0.],[0,-2,0])
        self.assertLess(decompose(c,a,a)["max_abs"]["left_export_residual"],1e-10)

    def test_preserves_parallel_row_order(self):
        self.case["branch"].insert(1,self.case["branch"][0])
        a=polar_state(self.case,[1,.97,1.1],[2,3,-5])
        b=copy.deepcopy(a)
        b["branch_from_mva"][1][1]-=1
        self.assertEqual(decompose(self.case,a,b)["peak"]["row"],2)

    def test_bad_input(self):
        for field,value in [("bus_ids",[19,4,4]),("bus_ids",[19,4.5,73]),("vm_pu",[1,1]),
                            ("branch_to_mva",[[0,0]]),("va_deg",[0,0,float("nan")]),("converged",False)]:
            with self.subTest(field=field), self.assertRaises(Unavailable):
                decompose(self.case,self.a,{**self.a,field:value})
        for case in [{**self.case,"userfcn":[]},{**self.case,"baseMVA":0},
                     {**self.case,"branch":[branch(19,4,r=0,x=0)]}]:
            with self.assertRaises(Unavailable):
                decompose(case,self.a,self.a)

    def test_150_deterministic_phase_tap_and_charging_combinations(self):
        rng=random.Random(871039)
        for _ in range(150):
            c=source()
            c["baseMVA"]=rng.choice((1,10,100,250))
            c["branch"][0]=branch(19,4,r=rng.uniform(0,.05),x=rng.choice((-1,1))*rng.uniform(.04,.3),
                                   b=rng.uniform(-.2,.2),tap=rng.uniform(.8,1.25),shift=rng.uniform(-70,70))
            states=[polar_state(c,[rng.uniform(.85,1.15) for i in range(3)],
                                  [rng.uniform(-180,180) for i in range(3)]) for _ in range(2)]
            r=decompose(c,*states)
            self.assertLess(max(r["max_abs"][k] for k in ("left_export_residual","right_export_residual")),1e-9)

    def test_cli_files_and_exit_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            files=[Path(tmp)/s for s in ("case","a","b","output")]
            for path,obj in zip(files,[self.case,self.a,self.b]):
                path.write_text(json.dumps(obj))
            args=[sys.executable,str(Path(__file__).with_name("decompose.py")),*map(str,files[:3]),"--output",str(files[3])]
            subprocess.run(args,check=True)
            self.assertEqual(json.loads(files[3].read_text())["status"],"compared")
            saved=files[3].read_bytes()
            self.assertEqual(subprocess.run(args,capture_output=True).returncode,2)
            self.assertEqual(files[3].read_bytes(),saved)
            files[3].unlink()
            files[1].write_text("{}")
            self.assertEqual(subprocess.run(args).returncode,2)
            self.assertEqual(json.loads(files[3].read_text())["status"],"unavailable")


if __name__ == "__main__":
    unittest.main()
