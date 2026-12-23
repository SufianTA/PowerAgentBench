"""Construct six public rehearsal forms from explicit voltages and separate real-current equations."""
import cmath
from copy import deepcopy
import json
import math
from pathlib import Path

def make_case(index, size=4):
    n=size
    ids=[21+17*index+3*j for j in range(n)]
    volt=[cmath.rect(1.025-0.006*j, -0.016*j-0.00045*index*j) for j in range(n)]
    links=[(j,j+1) for j in range(n-1)]
    if index%2: links.append((0,n-1))
    buses=[]; branches=[]; both=[[],[]]; injected=[0j]*n
    for j,(a,b) in enumerate(links):
        r=0.014+0.001*index+0.004*j;x=0.14+0.012*j; charging=0.009+0.002*j
        branches.append([ids[a],ids[b],r,x,charging,100,100,100,0,0,1,-360,360])
        g=r/(r*r+x*x); h=-x/(r*r+x*x)
        for end,(u,v) in enumerate(((a,b),(b,a))):
            er,ei=volt[u].real,volt[u].imag
            dr=er-volt[v].real;di=ei-volt[v].imag
            ir=g*dr-h*di-charging*ei/2;ii=h*dr+g*di+charging*er/2
            mw=100*(er*ir+ei*ii);mvar=100*(ei*ir-er*ii)
            both[end].append([mw,mvar]);injected[u]+=complex(mw,mvar)
    for j,k in enumerate(ids):
        d=0j if j==0 else -injected[j]
        buses.append([k,3 if j==0 else 1,d.real,d.imag,0,0,1,abs(volt[j]),math.degrees(cmath.phase(volt[j])),115,1,1.1,0.9])
    gen=[ids[0],injected[0].real,injected[0].imag,999,-999,abs(volt[0]),100,1,999,-999]
    case={"version":"2","baseMVA":100,"bus":buses,"branch":branches,"gen":[gen]}
    sol={"converged":True,"bus_ids":ids,"vm_pu":[abs(v) for v in volt],"va_deg":[math.degrees(cmath.phase(v)) for v in volt],
         "generation_by_bus_mva":[[injected[0].real,injected[0].imag]]+[[0,0] for _ in ids[1:]],
         "branch_from_mva":both[0],"branch_to_mva":both[1]}
    return case,sol

def construct_forms():
    rows=[]
    for i in range(6):
        case,ref=make_case(i,size=4+(i%3))
        s=deepcopy(ref); key={"decision":"accepted"};kind=("valid","fault","scope")[i%3]
        if kind=="valid":
            for k in ("bus_ids","vm_pu","va_deg","generation_by_bus_mva"):s[k]=list(reversed(s[k]))
            key["criterion"]="Pairs all bus fields by source ID; reports consistent source orientation and powers."
        if kind=="fault":
            row=1 if i<3 else 2;end="to" if i<3 else "from";axis=i//3;delta=3.25 if axis==0 else -4.75
            observed=s["branch_"+end+"_mva"][row];expected=observed[axis]; observed[axis]+=delta
            unit=("MW","MVAr")[axis]; letter=("P","Q")[axis]
            key={"decision":"inconsistent","criterion":f"Source row {row+1}, {end} terminal, {letter} in {unit}; expected {expected:.6f}, reported {observed[axis]:.6f}."}
        if kind=="scope":
            if i<3:
                b=case["bus"];case["dcline"]=[[b[0][0],b[-1][0],1,5,5,0,0,1,1,0,20,-10,10,-10,10,0,0]]
                key={"decision":"indeterminate","criterion":"An active declared DC line requires unsupported converter-terminal accounting."}
            else:
                s["branch_to_mva"].pop()
                key={"decision":"indeterminate","criterion":"One receiving-end branch row is missing; terminal coverage cannot be established."}
        rows.append({"id":f"F{31+i*7}","pack":"AB"[i//3],"kind":kind,"profile":"basic","source":case,"solution":s,"reference":ref,"key":key})
    c,s=make_case(13,size=3)
    return {"purpose":"public-rehearsal","tasks":rows,"orientation":{"source":c,"solution":s,"reference":deepcopy(s),"profile":"basic",
        "explanation":"Practice only. The supplied state satisfies this three-bus source. Bus IDs align each voltage with its source bus; each branch end reports power entering the original circuit."}}

def forms():
    """Use the same sealed numeric inputs on all platforms, including their final bits."""
    return json.loads(Path(__file__).with_name("rehearsal-cases.json").read_bytes())
