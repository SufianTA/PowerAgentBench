"""Fixed, source-oriented two-terminal AC operator tests. Standard library protocol."""
import argparse
import cmath
import hashlib
import json
import math
import random
import sys
from pathlib import Path


class Unsupported(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise Unsupported(message)


def number(x):
    require(type(x) in (int,float) and math.isfinite(x), "expected a finite number")
    return x


def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def cx(x):
    require(isinstance(x,list) and len(x)==2,"expected [real,imaginary]")
    return complex(number(x[0]),number(x[1]))


def pair(x):
    require(math.isfinite(x.real) and math.isfinite(x.imag),"nonfinite electrical response")
    return [float(x.real),float(x.imag)]


def packed(values):
    return {str(k):pair(v) for k,v in values.items()}


def model(case):
    require(isinstance(case,dict) and str(case.get("version"))=="2","expected MATPOWER v2")
    allowed={"version","baseMVA","bus","branch","gen","gencost","areas","bus_name","genfuel","gentype"}
    require(not set(case)-allowed,"unmodeled source extensions")
    require(number(case["baseMVA"])>0,"baseMVA must be positive")
    ids=[]; graph={}
    for row in case["bus"]:
        require(len(row)>=13 and type(row[0]) in (int,float) and number(row[0])==int(row[0]) and row[0]>0,"invalid bus row")
        i=int(row[0])
        require(i not in graph and row[1] in (1,2,3),"expected unique energized PQ/PV/reference buses")
        ids.append(i); graph[i]=set()
    branches=[]
    for n,row in enumerate(case["branch"],1):
        require(len(row)==13 and all(math.isfinite(number(x)) for x in row),"expected unsolved finite standard branch")
        f,t=row[:2]
        require(f in graph and t in graph and f!=t,"unsupported source branch endpoints")
        r,x,b=row[2:5]; tap,shift,status=row[8:11]
        require(tap>=0 and status in (0,1),"unsupported tap or service flag")
        f,t=int(f),int(t)
        # Include off-line edges when coloring so a spuriously energized row remains observable.
        graph[f].add(t); graph[t].add(f)
        if status:
            require(r!=0 or x!=0,"online branch has zero impedance")
            y=1/complex(r,x)
            a=cmath.rect(tap or 1.,math.radians(shift))
            d=y+complex(0,b/2)
            coeff=(d/abs(a)**2,-y/a.conjugate(),-y/a,d)
        else:
            coeff=(0j,)*4
        branches.append((f,t,coeff))
    require(branches,"expected at least one branch")
    return ids,graph,branches


def probes(ids,graph):
    colors={}
    for i in sorted(ids,key=lambda i:(-len(graph[i]),i)):
        forbidden={colors[j] for j in graph[i] if j in colors}
        c=0
        while c in forbidden:
            c+=1
        colors[i]=c
    k=max(colors.values())+1
    unit={i:cmath.rect(1,2*math.pi*colors[i]/k) for i in ids}
    rng=random.Random(624588)  # held-out algebraic input, independent of the recovered operator
    check={i:cmath.rect(rng.uniform(.91,1.09),rng.uniform(-.39,.39)) for i in sorted(ids)}
    return k,[{i:1+0j for i in ids},unit,check]


def make_plan(case):
    ids,graph,rows=model(case)
    k,vs=probes(ids,graph)
    return {"schema":"ac-operator-plan/v1","source_sha256":digest(case),"colors":k,
            "row_ids":[[n,f,t] for n,(f,t,_) in enumerate(rows,1)],
            "probes":[{"id":n,"voltage_pu":packed(v)} for n,v in enumerate(vs)]}


def currents(rows,v):
    return [(a*v[f]+b*v[t],c*v[f]+d*v[t]) for f,t,(a,b,c,d) in rows]


def stamp(f0,t0,zf,zt):
    # The first probe gives a+b. The second gives a*zf+b*zt.
    a=(t0-f0*zt)/(zf-zt)
    return a,f0-a


def nodal(rows):
    from collections import defaultdict
    y=defaultdict(complex)
    for f,t,(a,b,c,d) in rows:
        for key,v in (((f,f),a),((f,t),b),((t,f),c),((t,t),d)):
            y[key]+=v
    return y


def observations(plan, measured):
    return {"schema":"ac-operator-observations/v1","plan_sha256":digest(plan),
            "probes":[{"id":i,"currents_pu":[[*identity,pair(a),pair(b)] for identity,(a,b) in
                          zip(plan["row_ids"],answers,strict=True)]} for i,answers in enumerate(measured)]}


def assess(case,obs,*,tol=1e-8,vmax=1.1):
    require(number(tol)>0 and number(vmax)>0,"expected positive threshold and maximum voltage")
    ids,graph,rows=model(case)
    plan=make_plan(case)
    require(obs.get("schema")=="ac-operator-observations/v1" and obs.get("plan_sha256")==digest(plan),"plan binding mismatch")
    require(isinstance(obs.get("probes"),list) and len(obs["probes"])==3,"three probe responses required")
    _,vs=probes(ids,graph)
    measured=[]
    for i,x in enumerate(obs["probes"]):
        require(x.get("id")==i and isinstance(x.get("currents_pu"),list) and len(x["currents_pu"])==len(rows),"response roster mismatch")
        data={}
        for rec in x["currents_pu"]:
            require(isinstance(rec,list) and len(rec)==5 and type(rec[0])==int and 1<=rec[0]<=len(rows),"invalid terminal record")
            n=rec[0]
            require(rec[:3]==plan["row_ids"][n-1] and n not in data,"ambiguous or reversed terminal identity")
            data[n]=(cx(rec[3]),cx(rec[4]))
        measured.append([data[n] for n in range(1,len(rows)+1)])
    recovered=[]; errors=[]; conditioning=[]; bounds=[]; witness=None; counter=0
    for i,(f,t,source) in enumerate(rows):
        zf,zt=vs[1][f],vs[1][t]
        conditioning.append(abs(zf-zt))
        op=(*stamp(measured[0][i][0],measured[1][i][0],zf,zt),
            *stamp(measured[0][i][1],measured[1][i][1],zf,zt))
        delta=[abs(a-b) for a,b in zip(source,op)]
        err=max(delta)
        if witness is None or err>witness["abs_delta_pu"]:
            j=delta.index(err)
            witness={"row":i+1,"from_bus":f,"to_bus":t,"coefficient":("ff","ft","tf","tt")[j],
                     "source":pair(source[j]),"recovered":pair(op[j]),"abs_delta_pu":err}
        counter+=err>tol
        errors.append(err); recovered.append((f,t,op))
        bounds.append(case["baseMVA"]*vmax*vmax*max(sum(delta[:2]),sum(delta[2:])))
    def gaps(left,right):
        return [max(abs(i-j) for i,j in zip(a,b)) for a,b in zip(left,right)]
    flat=gaps(currents(rows,vs[0]),measured[0])
    third=gaps(currents(recovered,vs[2]),measured[2])
    a,b=nodal(rows),nodal(recovered)
    status=("outside_linear_model" if max(third)>tol else "different" if counter else "within_tolerance")
    return {"schema":"ac-operator-review/v1","source_sha256":digest(case),"plan_sha256":digest(plan),
            "status":status,"buses":len(ids),"branches":len(rows),"colors":plan["colors"],
            "min_probe_separation":min(conditioning),"coefficient_threshold_pu":tol,
            "mismatched_rows":counter,"peak_coefficient_error_pu":max(errors),"witness":witness,
            "flat_probe_mismatched_rows":sum(x>tol for x in flat),"flat_peak_current_error_pu":max(flat),
            "aggregate_branch_nodal_error_pu":max(abs(a[k]-b[k]) for k in a),
            "third_probe_prediction_error_pu":max(third),"voltage_bound_pu":vmax,
            "estimated_max_terminal_bound_mva":None if status=="outside_linear_model" else max(bounds),
            "scope":"linear fixed source-oriented branch current model only; numerical bound uses estimated coefficients"},recovered


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation",choices=("plan","review"))
    p.add_argument("case",type=Path)
    p.add_argument("observations",nargs="?",type=Path)
    p.add_argument("-o","--output",type=Path)
    a=p.parse_args()
    try:
        case=json.loads(a.case.read_text(encoding="utf-8"))
        if a.operation=="plan":
            require(a.observations is None,"plan accepts one case")
            report=make_plan(case)
        else:
            require(a.observations is not None,"supply measured terminal currents")
            report,_=assess(case,json.loads(a.observations.read_text(encoding="utf-8")))
    except (ValueError,OSError,TypeError,KeyError,OverflowError,IndexError,ZeroDivisionError) as e:
        report={"status":"unavailable","reason":str(e)}
    data=json.dumps(report,indent=2,allow_nan=False)+"\n"
    if a.output:
        with a.output.open("x",encoding="utf-8") as f:
            f.write(data)
    else:
        sys.stdout.write(data)
    return {"different":1,"outside_linear_model":2,"unavailable":2}.get(report.get("status"),0)


if __name__=="__main__":
    raise SystemExit(main())
