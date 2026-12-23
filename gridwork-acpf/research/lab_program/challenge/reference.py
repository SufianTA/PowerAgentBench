"""Recover the three analytic reference states using dense Cartesian power mismatches.

This is a cross-check of the clean development states and root multiplicity.
It does not infer individual challenge labels or call PowerGrid diagnostic code.
"""
import argparse
import json
from pathlib import Path
import numpy as np
import scipy
from scipy.optimize import root
from generate import three,dual


def recover(case, expected, guess):
    labels=[row[0] for row in case["bus"]]
    by_id={n:i for i,n in enumerate(labels)}
    buses,gens=case["bus"],case["gen"]
    base=case["baseMVA"]
    n=len(labels)
    adm=np.zeros((n,n),dtype=complex)
    terminal_coeff=[]
    for row in case["branch"]:
        f,t=by_id[row[0]],by_id[row[1]]
        a=(row[8] or 1)*np.exp(1j*np.deg2rad(row[9]))
        y=1/complex(row[2],row[3])
        sh=1j*row[4]/2
        block=np.array([[(y+sh)/abs(a)**2, -y/np.conj(a)],[-y/a,y+sh]])
        if not row[10]:
            block*=0
        adm[np.ix_([f,t],[f,t])]+=block
        terminal_coeff.append((f,t,block))
    for i,b in enumerate(buses):
        adm[i,i]+=complex(b[4],b[5])/base
    slack=next(i for i,b in enumerate(buses) if b[1]==3)
    slackv=gens[0][5]*np.exp(1j*np.deg2rad(buses[slack][8]))
    free=[i for i in range(n) if i!=slack]
    demands=np.array([complex(b[2],b[3]) for b in buses])
    schedule=-demands.copy()
    target={}
    for g in gens:
        if g[7]>0:
            i=by_id[g[0]]
            schedule[i]+=complex(g[1],g[2])
            target[i]=g[5]
    def make_v(x):
        v=np.full(n,slackv); v[free]=x[::2]+1j*x[1::2]
        return v
    def mismatch(x):
        v=make_v(x)
        w=v*np.conj(adm@v)-schedule/base
        equations=[]
        for i in free:
            equations += [w[i].real,(w[i].imag if buses[i][1]==1 else abs(v[i])**2-target[i]**2)]
        return equations
    z=root(mismatch,guess,tol=1e-11)
    if not z.success or max(map(abs,mismatch(z.x)))>1e-10:
        raise AssertionError(z.message)
    solved=make_v(z.x)
    reported=np.array(expected["vm_pu"])*np.exp(1j*np.deg2rad(expected["va_deg"]))
    err=abs(solved-reported)
    gen_from_network=solved*np.conj(adm@solved)*base+demands
    gen_from_report=np.array([complex(*z) for z in expected["generation_by_bus_mva"]])
    end_error=[]
    for k,(f,t,block) in enumerate(terminal_coeff):
        v=solved[[f,t]]
        power=v*np.conj(block@v)*base
        ends=[complex(*expected[name][k]) for name in ("branch_from_mva","branch_to_mva")]
        end_error.extend(abs(power-ends))
    result={"max_complex_voltage_pu":float(max(err)),
            "max_complex_terminal_error_mva":float(max(end_error)),
            "max_complex_generation_error_mva":float(max(abs(gen_from_report-gen_from_network))),
            "max_equation_mismatch_pu":float(max(map(abs,mismatch(z.x))))}
    if max(result.values())>1e-8:
        raise AssertionError(result)
    return result


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output",type=Path)
    out=ap.parse_args().output
    roots={"three_flat":(*three(),[1.,0.,1.,0.]),
           "high_start":(*dual(.75),[1.,0.]),"low_start":(*dual(.25),[.12,-.25])}
    result={"numpy":np.__version__,"scipy":scipy.__version__,
            "results":{name:recover(*args) for name,args in roots.items()}}
    out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result,allow_nan=False))
