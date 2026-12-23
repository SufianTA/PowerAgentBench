"""Designed mechanism controls and a runnable example for external current providers."""
import argparse
import copy
import json
import math
from pathlib import Path

from operators import assess, currents, make_plan, model, observations, probes


def fixture():
    def branch(x):
        return [17,42,0.,x,0.,200.,200.,200.,0.,0.,1,-360.,360.]
    return {"version":"2","baseMVA":100.,"bus":[[n,t,0,0,0,0,1,1,0,110,1,1.1,.9] for n,t in ((17,3),(42,1))],
            "gen":[[17,0,0,500,-500,1.,100,1,500,-500]],"branch":[branch(.1),branch(.2)]}


def example():
    source=fixture()
    altered=copy.deepcopy(source)
    altered["branch"][0][3],altered["branch"][1][3]=altered["branch"][1][3],altered["branch"][0][3]
    p=make_plan(source)
    ids,g,rows=model(source)
    native=model(altered)[2]
    _,vs=probes(ids,g)
    equal=observations(p,[currents(rows,v) for v in vs])
    swapped=observations(p,[currents(native,v) for v in vs])
    nonlin=copy.deepcopy(equal)
    # Nonlinear counterexample dI_f = (V_t-1)*(V_t-z_t). Both fitting probes are roots.
    for i,v in enumerate(vs):
        extra=(v[42]-1)*(v[42]-vs[1][42])
        coord=nonlin["probes"][i]["currents_pu"][0][3]
        coord[0]+=extra.real; coord[1]+=extra.imag
    report={}
    for name,data in (("identity",equal),("parallel_series_exchange",swapped),("voltage_dependent",nonlin)):
        report[name]=assess(source,data)[0]
    return source,swapped,report


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("new_directory",type=Path)
    args=ap.parse_args()
    args.new_directory.mkdir()
    case,obs,scores=example()
    for name,data in (("source",case),("plan",make_plan(case)),("measurements",obs),("controls",scores)):
        (args.new_directory/(name+".json")).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n",encoding="utf-8")
