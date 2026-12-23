"""Create the concealed study: two independent reference circuits and 24 variants."""
import argparse
import cmath
import copy
import hashlib
import json
import math
from pathlib import Path
import random

SEED = 31579261

def pair(value):
    return [value.real, value.imag]

def bus(n, kind, p, q, vm, va, gs=0., bs=0.):
    return [n, kind, p, q, gs, bs, 1, vm, va, 138, 1, 1.12, .88]

def gen(n, p, q, target, low=-250., high=250.):
    return [n, p, q, high, low, target, 100, 1, 450, -100]

def branch(f, t, r, x, b, tap=0, shift=0, status=1):
    return [f,t,r,x,b,900,900,900,tap,shift,status,-360,360]

def terminal(row, voltage, base):
    if not row[10]:
        return 0j,0j
    f,t,r,x,b = row[:5]
    tap = cmath.rect(row[8] or 1, math.radians(row[9]))
    vf,vt = voltage[f],voltage[t]
    coil = vf/tap
    series = (coil-vt)/complex(r,x)
    sf = coil * (series + 0.5j*b*coil).conjugate() * base
    st = vt * (-series + 0.5j*b*vt).conjugate() * base
    # Second formulation in polar coordinates, separately evaluated at each end.
    y = 1/complex(r,x)
    def polar(a,c,theta):
        return base * (a*a*complex(y.real,-y.imag-b/2)
                       - a*c*cmath.rect(1,theta)*y.conjugate())
    delta = cmath.phase(vf)-cmath.phase(vt)-cmath.phase(tap)
    sf2 = polar(abs(vf)/abs(tap),abs(vt),delta)
    st2 = polar(abs(vt),abs(vf)/abs(tap),-delta)
    if max(abs(sf-sf2),abs(st-st2)) > 1e-10:
        raise AssertionError("Reference terminal equations disagree")
    return sf,st

def three():
    base = 125.
    labels = [41,17,98]
    vm = [1.036,1.014,.973]
    va = [4.25,1.2,-3.]
    v = dict(zip(labels,[cmath.rect(m,math.radians(a)) for m,a in zip(vm,va)]))
    lines = [branch(41,17,.017,.142,.031),branch(41,17,.036,.231,.017),
             branch(17,98,.012,.175,.024,1.034,-1.5),
             branch(98,41,.042,.273,.007,status=0)]
    flows = [terminal(line,v,base) for line in lines]
    injections = {n:0j for n in labels}
    for line,(sf,st) in zip(lines,flows):
        injections[line[0]] += sf
        injections[line[1]] += st
    injections[17] += abs(v[17])**2*complex(.75,-1.25)
    demand = [complex(18,7),complex(68,12),-injections[98]]
    generated = [injections[n]+d for n,d in zip(labels,demand)]
    assert abs(generated[2]) == 0 and demand[2].real > 0
    buses = [bus(n,kind,d.real,d.imag,m,a,.75 if kind==2 else 0,1.25 if kind==2 else 0)
             for n,kind,d,m,a in zip(labels,[3,2,1],demand,vm,va)]
    generators = [gen(n,z.real,z.imag,m) for n,z,m in zip(labels[:2],generated[:2],vm[:2])]
    case = dict(version="2",baseMVA=base,bus=buses,gen=generators,branch=lines)
    state = dict(converged=True,bus_ids=labels,vm_pu=vm,va_deg=va,
                 generation_by_bus_mva=[pair(z) for z in generated],
                 branch_from_mva=[pair(p[0]) for p in flows],branch_to_mva=[pair(p[1]) for p in flows])
    return case,state

def dual(e):
    base,x,im = 125.,.5,-.1
    w = complex(e,im)
    # With Vslack=1 and r=b=0, S_load/base=(-Im(V)+j*(Re(V)-|V|²))/x.
    demand = complex(-im,e-abs(w)**2)*base/x
    assert abs(demand-complex(25,44.375)) < 1e-12
    line = branch(91,55,0,x,0)
    sf,st = terminal(line,{91:1+0j,55:w},base)
    assert abs(st+demand) < 1e-12 and abs(sf-st.conjugate())>1.
    case = dict(version="2",baseMVA=base,bus=[bus(91,3,0,0,1,0),bus(55,1,25,44.375,1,0)],
                gen=[gen(91,0,0,1)],branch=[line])
    state = dict(converged=True,bus_ids=[91,55],vm_pu=[1,abs(w)],va_deg=[0,math.degrees(cmath.phase(w))],
                 generation_by_bus_mva=[pair(sf),[0.,0.]],branch_from_mva=[pair(sf)],branch_to_mva=[pair(st)])
    return case,state

def create():
    rows=[]
    def start(which="three",profile="basic"):
        c,s = three() if which=="three" else dual(.75)
        return dict(case=c,profile=profile,solution=copy.deepcopy(s),reference=s)
    def add(tag, row, decision, loc, reason):
        rows.append((row,dict(change=tag,expected=decision,locations=loc,rationale=reason)))
    ok,bad,unknown = "accepted","inconsistent","indeterminate"
    a=start()
    add("nominal",a,ok,[],"Current-based manufactured three-bus state.")
    a=start("dual")
    a["solution"]=dual(.25)[1]
    add("second_root",a,ok,[],"Both roots solve the same P,Q demand exactly; voltage difference from the high root is real.")
    a=start()
    for k in ("bus_ids","vm_pu","va_deg","generation_by_bus_mva"):
        a["solution"][k]=[a["solution"][k][j] for j in (2,0,1)]
    add("identity_permutation",a,ok,[],"All bus-indexed vectors move together; alignment by ID recovers the state.")
    a=start(profile="qlim")
    g=a["case"]["gen"][1]
    new=copy.deepcopy(g)
    for k in [1,2,3,4,6,8,9]:
        g[k]/=2
        new[k]/=2
    a["case"]["gen"].append(new)
    add("split_regulator",a,ok,[],"Two colocated generators share target and original summed power and capability.")
    a=start()
    a["case"]["branch"][1][0:2]=[17,41]
    for k in ("solution","reference"):
        state=a[k]
        state["branch_from_mva"][1],state["branch_to_mva"][1]=state["branch_to_mva"][1],state["branch_from_mva"][1]
    add("undirected_line_reversed",a,ok,[],"Passive untapped line Y parameters are unchanged by reversal, with terminal powers exchanged.")
    a=start("dual")
    a["case"]["branch"].append(branch(55,91,.03,.2,.02,status=0))
    for k in ("solution","reference"):
        a[k]["branch_from_mva"].append([0.,0.])
        a[k]["branch_to_mva"].append([0.,0.])
    add("retained_offline_circuit",a,ok,[],"Adding a disconnected circuit with explicit zero quantities preserves the physical state.")
    a=start(profile="qlim")
    g=a["case"]["gen"][1]
    g[3]=a["reference"]["generation_by_bus_mva"][1][1]
    g[5]+=.025
    add("qmax_held",a,ok,[],"PV regulator sits below the requested voltage while providing its exact maximum reactive power.")
    a=start()
    a["case"]["baseMVA"]*=1.25
    for line in a["case"]["branch"]:
        line[2]*=1.25
        line[3]*=1.25
        line[4]/=1.25
    add("base_mva_reexpression",a,ok,[],"Series impedance pu scales with baseMVA while line charging scales inversely. MW/MVAr outputs stay invariant.")

    a=start()
    for k in ("branch_from_mva","branch_to_mva"):
        arr=a["solution"][k]
        arr[0],arr[1]=arr[1],arr[0]
    add("parallel_circuit_swap",a,bad,[f"branch:{i}:{e}" for i in (1,2) for e in ("from","to")],
        "Distinct parallel-circuit powers exchanged. Their bus totals remain identical.")
    a=start("dual")
    a["solution"]["branch_to_mva"][0][1]*=-1
    add("receiving_q_sign",a,bad,["branch:1:to"],"Only the receiving-terminal MVAr sign is inverted.")
    a=start()
    va={n:cmath.rect(m,math.radians(t)) for n,m,t in zip(a["solution"]["bus_ids"],a["solution"]["vm_pu"],a["solution"]["va_deg"])}
    wrong=copy.deepcopy(a["case"]["branch"][2])
    wrong[8]=1.
    sf,st=terminal(wrong,va,a["case"]["baseMVA"])
    a["solution"]["branch_from_mva"][2]=pair(sf)
    a["solution"]["branch_to_mva"][2]=pair(st)
    add("tap_magnitude_omitted",a,bad,["branch:3:from","branch:3:to"],"Export of circuit 3 uses unity tap although source ratio is 1.034; voltages and injections are unchanged.")
    a=start("dual")
    a["solution"]["generation_by_bus_mva"][1][1]=4.5
    add("phantom_generator",a,bad,["bus:55"],"Reported 4.5 MVAr generation at a bus with no installed generator.")
    a=start()
    a["solution"]["generation_by_bus_mva"][1][0]+=12
    add("generation_reporting_bias",a,bad,["bus:17"],"Only source bus 17's reported total generation gains 12 MW.")
    a=start()
    a["solution"]["branch_from_mva"][3]=[-2.,1.5]
    add("offline_flow",a,bad,["branch:4:from"],"A disabled circuit reports a nonzero sending-end power.")
    a=start(profile="qlim")
    g=a["case"]["gen"][1]
    g[3]=a["reference"]["generation_by_bus_mva"][1][1]-6
    g[5]+=.025
    add("q_outside_capability",a,bad,["bus:17"],"At a voltage below target its actual injection exceeds the declared Qmax by 6 MVAr.")
    a=start("dual")
    a["solution"]["vm_pu"][1]+=.04
    add("stale_bus_magnitude",a,bad,["bus:55"],"Only bus 55 voltage magnitude changed; both terminal and nodal mismatches are consequences.")

    a=start("dual")
    a["case"]["dcline"]=[[91,55,1,5,5,0,0,1,1,0,20,-10,10,-10,10,0,0]]
    add("active_dc_declaration",a,unknown,[],"An active DC branch needs converter injections absent from the supported contract.")
    a=start()
    a["solution"]["branch_to_mva"].pop(1)
    add("missing_terminal_record",a,unknown,[],"A complete source-oriented terminal record is absent.")
    a=start()
    a["solution"]["bus_ids"][2]=17
    add("duplicate_bus_identity",a,unknown,[],"A duplicate bus ID makes alignment of the remaining states ambiguous.")
    a=start("dual")
    a["case"]["bus"][0][1]=2
    add("missing_reference",a,unknown,[],"The energized component has no fixed reference.")
    a=start(profile="qlim")
    g=copy.deepcopy(a["case"]["gen"][1])
    g[5]+=.04
    a["case"]["gen"].append(g)
    add("conflicting_regulator_targets",a,unknown,[],"Colocated local generators demand incompatible voltage targets.")
    a=start("dual")
    a["case"]["branch"][0][2:4]=[0.,0.]
    add("ideal_series_element",a,unknown,[],"An ideal zero-impedance link requires a different algebraic representation.")
    a=start(profile="qlim")
    a["case"]["gen"][1][4]=None
    add("missing_q_limit",a,unknown,[],"A JSON null gives no information about lower reactive capability.")
    a=start("dual")
    a["solution"]["converged"]=False
    add("candidate_declares_nonconvergence",a,unknown,[],"A reported nonconvergence cannot be certified as a solved state.")
    random.Random(SEED).shuffle(rows)
    inputs,key=[],[]
    for i,(row,label) in enumerate(rows,1):
        cid=f"C{i:02d}"
        inputs.append(dict(id=cid,**row))
        key.append(dict(id=cid,**label))
    assert all(sum(r["expected"]==v for r in key)==8 for v in [ok,bad,unknown])
    return inputs,key

def encode(rows):
    return ("[\n"+",\n".join(json.dumps(r,sort_keys=True,separators=(",",":"),allow_nan=False) for r in rows)+"\n]\n").encode("ascii")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination",type=Path)
    destination=parser.parse_args().destination
    destination.mkdir(parents=True,exist_ok=True)
    for name,rows in zip(("inputs.json","key.json"),create()):
        data=encode(rows)
        (destination/name).write_bytes(data)
        print(name,len(data),hashlib.sha256(data).hexdigest())
