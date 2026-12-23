"""Define minimal independent generator-identity cases and native Octave input files."""
import copy
import json
import sys
import tarfile
from pathlib import Path

import numpy as np
from scipy.io import savemat


def generator(bus,p,vg,on):
    return [bus,p,0.,400.,-400.,vg,100.,on,500.,-500.]


def fixture(kind,ordering,status=(0,1),inactive_target=None):
    ref,pv=generator(1,0.,1.035,1),generator(2,28.,1.055,1)
    sources=[ref,pv]
    bus={"pv":2,"ref":1,"pq":3}.get(kind)
    if bus:
        first=generator(bus,7.,inactive_target if inactive_target is not None else (ref[5] if bus==1 else pv[5]),status[0])
        second=generator(bus,28.,ref[5] if bus==1 else pv[5],status[1])
        group=[first,second] if ordering=="forward" else [second,first]
        sources=([ref] if bus!=1 else [])+group+([pv] if bus!=2 else [])
    return {"version":"2","baseMVA":100.,
            "bus":[[1,3,0,0,0,0,1,1.035,0,110,1,1.1,.9],
                   [2,2,8,5,0,0,1,1.055,0,110,1,1.1,.9],
                   [3,1,65,38,0,0,1,1.0,0,110,1,1.1,.9]],
            "gen":sources,
            "branch":[[i,j,.02,x,.012,200,200,200,0,0,1,-360,360]
                      for i,j,x in ((1,2,.19),(2,3,.12),(1,3,.24))]}


def prepare(folder,archive):
    folder.mkdir(exist_ok=True)
    cases={"single":fixture("single","forward")}
    for kind in ("pv","ref","pq"):
        for order in ("forward","reverse"):
            cases[kind+"_"+order]=fixture(kind,order)
    for name,status in (("both_online",(1,1)),("all_off",(0,0))):
        for order in ("forward","reverse"):
            cases[name+"_"+order]=fixture("pv",order,status)
    for order in ("forward","reverse"):
        cases["inactive_vg_"+order]=fixture("pv",order,inactive_target=1.19)
    with tarfile.open(archive) as t:
        cases["case1888rte"]=json.load(t.extractfile("ledger/case1888rte-source.json"))
    for name,case in cases.items():
        mpc={k:np.asarray(v,dtype=float) if k in ("bus","gen","branch") else v for k,v in case.items()}
        savemat(folder/(name+".mat"),{"mpc":mpc})
        (folder/(name+".json")).write_text(json.dumps(case,allow_nan=False))
    (folder/"names.txt").write_text("\n".join([*cases,"pglib_opf_case197_snem","pglib_opf_case588_sdet","pglib_opf_case793_goc"])+"\n")


if __name__=="__main__":
    prepare(Path(sys.argv[1]),Path(sys.argv[2]))
