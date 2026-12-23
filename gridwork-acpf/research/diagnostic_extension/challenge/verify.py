"""Recompute clean states from the sources with a dense complex admittance and Cartesian root solver."""
import argparse
import copy
import math
from pathlib import Path

import numpy as np
from scipy.optimize import root

from generate import BASES, make, network, canon, emit

def solve(name, low=False):
    case,expected=network(name,low)
    base=case['baseMVA']
    bus=np.asarray(case['bus']); by={int(row[0]):i for i,row in enumerate(bus)}
    n=len(bus)
    y=np.diag((bus[:,4]+1j*bus[:,5])/base)
    ends=[]
    for line in case['branch']:
        f,t=by[int(line[0])],by[int(line[1])]
        if line[10]:
            ys=1/complex(line[2],line[3])
            tap=(line[8] or 1.)*np.exp(1j*np.deg2rad(line[9]))
            ff=(ys+0.5j*line[4])/abs(tap)**2
            ft=-ys/np.conj(tap)
            tf=-ys/tap
            tt=ys+0.5j*line[4]
        else:ff=ft=tf=tt=0j
        ends.append((f,t,ff,ft,tf,tt))
        y[f,f]+=ff;y[f,t]+=ft;y[t,f]+=tf;y[t,t]+=tt
    gen=np.asarray(case['gen']); pg=np.zeros(n);qg=np.zeros(n);vset=bus[:,7].copy()
    for g in gen:
        if g[7]:
            i=by[int(g[0])];pg[i]+=g[1];qg[i]+=g[2];vset[i]=g[5]
    p=(pg-bus[:,2])/base;q=(qg-bus[:,3])/base
    non=np.flatnonzero(bus[:,1]!=3)
    pv=np.flatnonzero(bus[:,1]==2)
    pq=np.flatnonzero(bus[:,1]==1)
    fixed=vset*np.exp(1j*np.deg2rad(bus[:,8]))
    def voltage(u):
        v=fixed.copy();v[non]=u[:len(non)]+1j*u[len(non):]; return v
    def mismatch(u):
        v=voltage(u);s=v*np.conj(y@v)
        return np.r_[s.real[non]-p[non],s.imag[pq]-q[pq],abs(v[pv])**2-vset[pv]**2]
    u0=np.r_[np.ones(len(non)),np.zeros(len(non))]
    if low:u0[list(non).index(by[873])]=.12
    res=root(mismatch,u0,tol=1e-11)
    if max(abs(mismatch(res.x)))>2e-9:raise AssertionError(res.message)
    v=voltage(res.x)
    ref=np.array(expected['vm_pu'])*np.exp(1j*np.deg2rad(expected['va_deg']))
    vgap=float(max(abs(v-ref)))
    g=base*v*np.conj(y@v)+(bus[:,2]+1j*bus[:,3])
    gref=np.array([complex(*x) for x in expected['generation_by_bus_mva']])
    ggap=float(max(abs(g-gref)))
    terminal=[]
    for idx,(f,t,ff,ft,tf,tt) in enumerate(ends):
        sf=base*v[f]*np.conj(ff*v[f]+ft*v[t])
        st=base*v[t]*np.conj(tf*v[f]+tt*v[t])
        terminal.extend([abs(sf-complex(*expected['branch_from_mva'][idx])),
                         abs(st-complex(*expected['branch_to_mva'][idx]))])
    tgap=float(max(terminal))
    if vgap>=1e-8 or max(tgap,ggap)>=1e-6: raise AssertionError((name,low,vgap,tgap,ggap))
    return {'root':('low' if low else 'default'),'buses':n,'branches':len(ends),'max_voltage_complex_pu':vgap,
            'max_terminal_complex_mva':tgap,'max_bus_generation_complex_mva':ggap,
            'max_cartesian_equation_residual':float(max(abs(mismatch(res.x))))}

def verify_twins(rows,keys):
    twins=[x for x,k in zip(rows,keys) if k['stratum']=='ambiguous']
    if len(twins)!=2 or canon({k:v for k,v in twins[0].items() if k!='id'})!=canon({k:v for k,v in twins[1].items() if k!='id'}):
        raise AssertionError('The two declared histories require identical observables')
    _,high=network('fork');_,low=network('fork',True)
    c=twins[0]['solution']
    vrepair=copy.deepcopy(c)
    for field in ('vm_pu','va_deg'): vrepair[field][1]=high[field][1]
    qrepair=copy.deepcopy(c)
    qrepair['branch_from_mva'][0][1]=low['branch_from_mva'][0][1]
    qrepair['generation_by_bus_mva'][0][1]=low['generation_by_bus_mva'][0][1]
    if vrepair!=high or qrepair!=low:raise AssertionError('Repair paths do not restore both complete roots')
    return {'observation_pairs':1,'distinct_planted_histories':2,'physically_admissible_completions':2,
            'high_terminal_q_mvar':high['branch_from_mva'][0][1], 'low_terminal_q_mvar':low['branch_from_mva'][0][1]}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('output',type=Path);a=parser.parse_args()
    rows,keys=make()
    results={'solves':{k:solve(k) for k in BASES},'fork_low':solve('fork',True),
             'ambiguous_completions':verify_twins(rows,keys)}
    emit(a.output,results);print(results)
