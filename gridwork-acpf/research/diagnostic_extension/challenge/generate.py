"""Generate concealed reference-field counterfactuals; no product modules are imported."""
import argparse
import cmath
import copy
import hashlib
import json
import math
from pathlib import Path
import random

BASES = {"radial": 80., "mesh": 150., "islands": 60., "fork": 96.}
VM = "vm_pu"
VA = "va_deg"
P = "p_mw"
Q = "q_mvar"

def canon(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def digest(v):
    return hashlib.sha256(canon(v)).hexdigest()

def emit(p, v):
    p.write_bytes(canon(v)+b"\n")

def clean(x):
    x = round(float(x), 10)
    return x if abs(x) > 5e-11 else 0.0

def pair(z):
    return [clean(z.real), clean(z.imag)]

def br(f,t,r,x,b=0.,tap=0.,shift=0.,on=1):
    return [f,t,r,x,b,400,400,400,tap,shift,on,-360.,360.]

def term(row,v,base):
    if not row[10]:
        return 0j,0j
    f,t,r,x,b=row[:5]
    a=cmath.rect(row[8] or 1.0,math.radians(row[9]))
    vf,vt=v[f],v[t]
    c=vf/a
    i=(c-vt)/complex(r,x)
    return base*c*(i+0.5j*b*c).conjugate(),base*vt*(-i+0.5j*b*vt).conjugate()

def specifications(name, low=False):
    # (ID, type, real voltage, imaginary voltage, Gs MW, Bs MVAr, kV)
    if name == "radial":
        nodes=[(804,3,1.025,.04,0.,0.,115.),(23,1,1.011,.019,0.,1.,115.),
               (178,1,.991,.009,0.,0.,115.),(62,1,.976,-.009,.15,-.6,115.)]
        return nodes,[br(804,23,.012,.131,.014),br(178,23,.033,.181,.012),
                      br(23,62,.02,.157,.021)]
    if name == "mesh":
        nodes=[(15,3,1.035,.01,0.,0.,220.),(92,2,1.029,.022,0.3,.8,220.),
               (206,1,1.006,-.027,0.,0.,110.),(44,1,.992,-.04,0.,0.,110.),
               (311,1,.982,-.069,.2,1.,110.)]
        return nodes,[br(15,92,.022,.17,.018),br(15,206,.012,.133,.021,1.026,-1.1),
                      br(92,44,.014,.176,.02,1.022,1.3),br(206,44,.011,.094,.012),
                      br(206,311,.022,.173,.019),br(311,44,.032,.208,.027),
                      br(44,311,.023,.132,.018),br(92,311,.04,.19,.03,on=0)]
    if name == "islands":
        nodes=[(411,3,1.031,.03,0.,0.,138.),(67,1,1.013,.012,0.,.2,138.),
               (720,1,.993,-.013,0.,0.,138.),(53,3,1.018,-.037,0.,0.,69.),
               (950,2,1.011,-.008,.1,-.4,69.),(124,1,.983,-.059,0.,0.,69.)]
        return nodes,[br(411,67,.016,.133,.014),br(67,720,.018,.144,.015),
                      br(53,950,.019,.155,.014),br(124,950,.025,.151,.023),
                      br(53,124,.026,.203,.022),br(720,53,.04,.22,on=0)]
    if name == "fork":
        nodes=[(35,3,1.,0.,0.,0.,69.),(873,1,.2 if low else .8,-.125,0.,0.,69.),
               (99,1,.965,-.055,0.,0.,69.)]
        return nodes,[br(35,873,0.,.4),br(35,99,.02,.23)]
    raise ValueError(name)

def network(name, low=False):
    nodes,lines=specifications(name,low)
    base=BASES[name]
    v={n:complex(re,im) for n,_,re,im,*rest in nodes}
    sums={n:0j for n in v}
    flows=[]
    for line in lines:
        sf,st=term(line,v,base)
        flows.append((sf,st))
        sums[line[0]]+=sf
        sums[line[1]]+=st
    buses,gens,gg=[],[],[]
    for n,kind,re,im,gs,bs,kv in nodes:
        inj=sums[n]+complex(gs,-bs)*abs(v[n])**2
        load=complex(13.,4.) if kind in (2,3) else -inj
        gen=load+inj if kind in (2,3) else 0j
        # Published case-supplied initial technical values are independent of root.
        vm=clean(abs(v[n])) if kind in (2,3) else 1.0
        va=clean(math.degrees(cmath.phase(v[n]))) if kind==3 else 0.0
        buses.append([n,kind,*pair(load),gs,bs,1,vm,va,kv,1,1.15,.5])
        if kind in (2,3):
            gens.append([n,clean(gen.real) if kind==2 else 0.,0.,1000.,-1000.,vm,base,1,1000.,-1000.])
        gg.append(pair(gen))
    case={"version":"2","baseMVA":base,"bus":buses,"gen":gens,"branch":lines}
    sol={"converged":True,"bus_ids":list(v),"vm_pu":[clean(abs(z)) for z in v.values()],
         "va_deg":[clean(math.degrees(cmath.phase(z))) for z in v.values()],
         "generation_by_bus_mva":gg,"branch_from_mva":[pair(x) for x,_ in flows],
         "branch_to_mva":[pair(y) for _,y in flows]}
    return case,sol

def B(n,q):
    return {"location":f"bus:{n}","quantity":q}

def T(row,side,q):
    return {"location":f"branch:{row}:{side}","quantity":q}

def change(state,field,delta):
    loc,q=field["location"].split(":"),field["quantity"]
    if loc[0]=="bus":
        i=state["bus_ids"].index(int(loc[1]))
        if q in (VM,VA):
            state[q][i]=clean(state[q][i]+delta)
            return
        pair=state["generation_by_bus_mva"][i]
    else:
        pair=state["branch_"+loc[2]+"_mva"][int(loc[1])-1]
    j=(P,Q).index(q)
    pair[j]=clean(pair[j]+delta)

def reorder(s):
    idx=list(range(len(s["bus_ids"])))[::-1]
    for k in ("bus_ids",VM,VA,"generation_by_bus_mva"):
        s[k]=[s[k][i] for i in idx]

def make():
    observations=[]
    def add(net,group,desc,edits=(),custom=None,reference="bound",verdict="inconsistent",planted=None,plausible=None):
        c,anchor=network(net)
        candidate=copy.deepcopy(anchor); ref=copy.deepcopy(anchor)
        for field,delta in edits: change(candidate,field,delta)
        if custom: custom(c,candidate,ref)
        if reference=="missing": ref=None
        h=digest(c) if ref is not None else None
        if reference=="unbound": h=None
        if reference=="mismatch": h=digest({"other_source":c})
        item={"case":c,"profile":"basic","solution":candidate,"reference":ref,"reference_case_sha256":h}
        gold={"network":net,"stratum":group,"description":desc,"decision":verdict,
              "planted_fields":planted if planted is not None else [f for f,_ in edits],
              "reference_kind":reference}
        if plausible:gold["physical_completions"]=plausible
        observations.append((item,gold))
    singles=[
      ("radial",B(178,VM),.017),("radial",B(23,VA),2.6),("radial",B(804,Q),8.2),
      ("radial",T(2,"to",P),-6.7),("radial",T(1,"from",Q),-7.3),
      ("mesh",B(311,VM),-.026),("mesh",B(44,VA),-1.9),("mesh",B(92,P),9.4),
      ("mesh",B(15,Q),-8.3),("mesh",T(3,"to",Q),-8.8),("mesh",T(8,"from",P),4.2),
      ("islands",B(67,VM),.012),("islands",B(124,VA),.89),("islands",B(950,Q),6.25),
      ("islands",T(4,"from",Q),5.8),("islands",T(2,"to",P),8.0),
      ("fork",B(873,VA),-1.4),("fork",T(2,"to",P),-2.8)]
    for i,(net,field,delta) in enumerate(singles):
        def noise(c,s,r):
            if i%3==0:reorder(s)
            if i%4==0:reorder(r)
            if i%5==0:
                pq=next(b[0] for b in c["bus"] if b[1]==1)
                change(s,B(pq,VA),360.)
        add(net,"single","Single planted report field, plus electrically equivalent representation where specified",[(field,delta)],noise)
    joints=[("radial",[(B(62,VM),-.016),(B(62,VA),1.15)]),
            ("mesh",[(T(1,"from",P),10.),(T(1,"to",P),-10.)]),
            ("islands",[(B(411,P),4.2),(B(53,Q),-4.2)]),
            ("fork",[(B(99,VA),1.5),(T(1,"to",Q),-6.4)]),
            ("mesh",[(B(92,P),5.),(B(92,Q),4.)]),
            ("radial",[(T(2,"from",Q),7.),(T(2,"to",Q),-6.2)]),
            ("mesh",[(B(44,VM),.012),(B(44,VA),1.1),(T(8,"to",Q),3.)]),
            ("islands",[(B(67,VA),1.),(T(1,"from",P),-3.),(B(53,P),-4.)])]
    for net,edits in joints:add(net,"joint","Planted joint field changes",edits)
    add("radial","clean","Ordinary clean target",verdict="accepted")
    add("islands","clean","Bus-array permutation",custom=lambda c,s,r:reorder(s),verdict="accepted")
    add("mesh","clean","Phasor wrap on PQ bus",custom=lambda c,s,r:change(s,B(206,VA),360),verdict="accepted")
    add("fork","clean","Second feasible root on an independent branch",custom=lambda c,s,r:s.update(network("fork",True)[1]),verdict="accepted")
    add("mesh","clean","Reference rows reordered",custom=lambda c,s,r:reorder(r),verdict="accepted")
    add("islands","clean","Valid state with no reference",reference="missing",verdict="accepted")
    for i,(net,field,d) in enumerate([("radial",B(62,VA),1.1),("mesh",T(3,"from",Q),6.7),
        ("islands",B(411,Q),-8.),("mesh",B(311,VM),.024),("fork",T(2,"to",P),3.4),("islands",B(720,VA),1.35)]):
        kind=["missing","unbound","mismatch","inconsistent","incomplete","nonconverged"][i]
        def badref(c,s,r):
            if kind=="inconsistent":change(r,T(1,"from",Q),9.1)
            if kind=="incomplete":r["branch_to_mva"].pop()
            if kind=="nonconverged":r["converged"]=False
        add(net,"unavailable","Inconsistent state with unusable comparison reference",[(field,d)],badref,kind)
    def mixed(c,s,r):
        c2,low=network("fork",True)
        assert c==c2
        ix=s["bus_ids"].index(873)
        for k in (VM,VA):s[k][ix]=low[k][ix]
    left=[B(873,VM),B(873,VA)]
    right=[B(35,Q),T(1,"from",Q)]
    add("fork","ambiguous","History H: low-root bus phasor copied into otherwise high-root state",custom=mixed,
        planted=left,plausible=[left,right])
    add("fork","ambiguous","History L: high-root source generator Q and sending branch Q copied into otherwise low-root state",custom=mixed,
        planted=right,plausible=[left,right])
    add("mesh","unsupported","Incomplete reported terminal array",custom=lambda c,s,r:s["branch_to_mva"].pop(),verdict="indeterminate")
    add("islands","unsupported","Unknown submitted bus identity",custom=lambda c,s,r:s["bus_ids"].__setitem__(2,749),verdict="indeterminate")
    add("radial","unsupported","Declared in-service DC converter",custom=lambda c,s,r:c.update(dcline=[[804,62,1,20,19,0,0,1,1,0,100,-50,50,-50,50,1,0]]),verdict="indeterminate")
    random.Random(974371353).shuffle(observations)
    items,keys=[],[]
    for i,(row,k) in enumerate(observations,1):
        uid=f"L{i:02d}"; items.append(dict(id=uid,**row));keys.append(dict(id=uid,**k))
    return items,keys

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("directory",type=Path);a=p.parse_args()
    a.directory.mkdir(parents=True,exist_ok=True)
    rows,keys=make();emit(a.directory/"inputs.json",rows);emit(a.directory/"key.json",keys)
