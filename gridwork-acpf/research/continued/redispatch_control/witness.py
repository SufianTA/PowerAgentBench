"""Independently assess a finite, fixed-topology RTS-73 AC-OPF witness."""

import cmath
import math


def validate(original, state):
    buses, branches, machines = original["bus"], original["branch"], original["gen"]
    base = original["baseMVA"]
    assert state["bus_ids"] == [int(r[0]) for r in buses]
    assert state["gen_bus"] == [int(r[0]) for r in machines]
    assert state["branches"] == [[int(r[0]),int(r[1])] for r in branches]
    assert all(len(x)==n for x,n in ((state["vm"],len(buses)),(state["va"],len(buses)),
                                       (state["gen"],len(machines)),(state["terminal"],len(branches))))
    values=state["vm"]+state["va"]+[v for pair in state["gen"]+state["terminal"] for v in pair]
    if not all(math.isfinite(v) for v in values):
        raise ValueError("nonfinite OPF physical result")
    V={int(b[0]):cmath.rect(v,math.radians(a)) for b,v,a in zip(buses,state["vm"],state["va"],strict=True)}
    angles=dict(zip(state["bus_ids"],state["va"],strict=True))
    balance={i:0j for i in V}
    err={key:0.0 for key in ("bus_balance_p_pu","bus_balance_q_pu","voltage_bound_pu",
         "gen_p_bound_pu","gen_q_bound_pu","offline_gen_pq_pu","terminal_equation_pu",
         "branch_mva_excess_pu","branch_angle_excess_deg")}
    margins={"min_online_p_margin_mw":math.inf,"min_online_q_margin_mvar":math.inf,
             "min_voltage_margin_pu":math.inf,"min_branch_rating_margin_mva":math.inf}
    online=0
    for row,(p,q) in zip(machines,state["gen"],strict=True):
        if row[7]<=0:
            err["offline_gen_pq_pu"]=max(err["offline_gen_pq_pu"],abs(p)/base,abs(q)/base)
            continue
        online+=1
        balance[int(row[0])]+=complex(p,q)
        p_margin=min(p-row[9],row[8]-p)
        q_margin=min(q-row[4],row[3]-q)
        err["gen_p_bound_pu"]=max(err["gen_p_bound_pu"],-p_margin/base)
        err["gen_q_bound_pu"]=max(err["gen_q_bound_pu"],-q_margin/base)
        margins["min_online_p_margin_mw"]=min(margins["min_online_p_margin_mw"],p_margin)
        margins["min_online_q_margin_mvar"]=min(margins["min_online_q_margin_mvar"],q_margin)
    for row in buses:
        i=int(row[0]); v=abs(V[i])
        balance[i]-=complex(row[2],row[3])+complex(row[4],-row[5])*v*v
        vmargin=min(v-row[12],row[11]-v)
        err["voltage_bound_pu"]=max(err["voltage_bound_pu"],-vmargin)
        margins["min_voltage_margin_pu"]=min(margins["min_voltage_margin_pu"],vmargin)
    counts={"online_generators":online,"rated_branches":0,"angle_bounded_branches":0}
    for row,report in zip(branches,state["terminal"],strict=True):
        f,t=map(int,row[:2]); u,v=V[f],V[t]
        sf=st=0j
        if row[10]>0:
            ys=1/complex(row[2],row[3])
            charging=0.5j*row[4]
            tap=cmath.rect(row[8] or 1.0,math.radians(row[9]))
            sf=base*u*((ys+charging)*u/abs(tap)**2-ys*v/tap.conjugate()).conjugate()
            st=base*v*((ys+charging)*v-ys*u/tap).conjugate()
            if row[5]>0:
                counts["rated_branches"]+=1
                margin=row[5]-max(abs(sf),abs(st))
                err["branch_mva_excess_pu"]=max(err["branch_mva_excess_pu"],-margin/base)
                margins["min_branch_rating_margin_mva"]=min(margins["min_branch_rating_margin_mva"],margin)
            if (row[11]!=0 or row[12]!=0) and (row[11]>-360 or row[12]<360):
                counts["angle_bounded_branches"]+=1
                delta=angles[f]-angles[t]
                if row[11]>-360:
                    err["branch_angle_excess_deg"]=max(err["branch_angle_excess_deg"],row[11]-delta)
                if row[12]<360:
                    err["branch_angle_excess_deg"]=max(err["branch_angle_excess_deg"],delta-row[12])
        balance[f]-=sf;balance[t]-=st
        err["terminal_equation_pu"]=max(err["terminal_equation_pu"],
            *(abs(x-y)/base for x,y in zip(report,(sf.real,sf.imag,st.real,st.imag),strict=True)))
    err["bus_balance_p_pu"]=max(abs(s.real)/base for s in balance.values())
    err["bus_balance_q_pu"]=max(abs(s.imag)/base for s in balance.values())
    ok=all(v<=(1e-5 if k.endswith("deg") else 1e-6) for k,v in err.items())
    return {"passes":ok,"maxima":err,"margins":margins,"counts":counts}
