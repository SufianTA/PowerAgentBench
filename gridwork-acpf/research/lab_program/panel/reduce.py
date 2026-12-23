"""Make a conditional two-bus equivalent of a PV bus at fixed neighbor phasors."""
import cmath
import math


def reduced_pv(case, state, bus_id):
    base = case["baseMVA"]
    pos = state["bus_ids"].index(bus_id)
    volts = {n:cmath.rect(m,math.radians(a)) for n,m,a in
             zip(state["bus_ids"],state["vm_pu"],state["va_deg"],strict=True) if m is not None}
    b = next(row for row in case["bus"] if row[0]==bus_id)
    if b[1] != 2: raise ValueError("Reduction requires a source PV bus")
    self_y, offset = complex(b[4],b[5])/base, 0j
    incident = []
    for i,line in enumerate(case["branch"],1):
        f,t = map(int,line[:2])
        if line[10]<=0 or bus_id not in (f,t): continue
        if f==t: raise ValueError("Self loop not supported in local reduction")
        incident.append(i)
        y = 1/complex(line[2],line[3])
        tap = cmath.rect(line[8] or 1,math.radians(line[9]))
        sh = 0.5j*line[4]
        if f==bus_id:
            self_y += (y+sh)/abs(tap)**2
            offset -= y/tap.conjugate()*volts[t]
        else:
            self_y += y+sh
            offset -= y/tap*volts[f]
    if not incident or abs(self_y)==0: raise ValueError("Cannot reduce an electrically isolated target")
    external = -offset/self_y
    z = 1/self_y
    terminal = volts[bus_id]*((volts[bus_id]-external)*self_y).conjugate()*base
    gen = terminal+complex(b[2],b[3])
    rows = [r for r in case["gen"] if int(r[0])==bus_id and r[7]>0]
    if not rows: raise ValueError("PV source lacks an online regulator")
    bus_rows = [[1,3,0,0,0,0,1,abs(external),math.degrees(cmath.phase(external)),1,1,2,.1],
                [2,2,b[2],b[3],0,0,1,abs(volts[bus_id]),math.degrees(cmath.phase(volts[bus_id])),1,1,2,.1]]
    caps = [list(r[:10]) for r in rows]
    for row in caps: row[0]=2
    target_case = {"version":"2","baseMVA":base,"bus":bus_rows,
             "gen":[[1,0,0,1e7,-1e7,abs(external),base,1,1e7,-1e7]]+caps,
             "branch":[[1,2,z.real,z.imag,0,0,0,0,0,0,1,-360,360]]}
    left = external*((external-volts[bus_id])*self_y).conjugate()*base
    candidate = {"converged":True,"bus_ids":[1,2],"vm_pu":[abs(external),abs(volts[bus_id])],
                 "va_deg":[math.degrees(cmath.phase(external)),math.degrees(cmath.phase(volts[bus_id]))],
                 "generation_by_bus_mva":[[left.real,left.imag],[gen.real,gen.imag]],
                 "branch_from_mva":[[left.real,left.imag]],"branch_to_mva":[[terminal.real,terminal.imag]]}
    obs = state["generation_by_bus_mva"][pos]
    details = {"bus":bus_id,"source_incident_rows":incident,"source_reported_Q_mvar":obs[1],
               "reduced_Q_mvar":gen.imag,"source_minus_reduced_q_mvar":obs[1]-gen.imag,
               "source_minus_reduced_p_mw":obs[0]-gen.real,"source_target":caps[0][5],
               "candidate_vm_pu":abs(volts[bus_id]),"equivalent_slack_vm_pu":abs(external),
               "equivalent_branch_z_pu":[z.real,z.imag],"local_generator_rows":len(caps)}
    return target_case,candidate,details
