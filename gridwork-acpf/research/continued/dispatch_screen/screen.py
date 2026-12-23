"""Necessary active-power coverage test for literal, passive fixed-dispatch MATPOWER v2 cases."""
import argparse
from decimal import Decimal, DecimalException, Inexact, localcontext
import hashlib
import json
from pathlib import Path
import re


class OutsideProfile(ValueError):
    pass


NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", re.ASCII)
MATRICES = {"bus", "gen", "branch", "gencost", "areas"}
LABELS = {"bus_name", "genfuel", "gentype"}


def number(token):
    if not NUMBER.fullmatch(token):
        raise OutsideProfile("nonliteral or nonfinite number")
    value = Decimal(token)
    if value and (value.adjusted() < -300 or value.adjusted() > 300):
        raise OutsideProfile("numeric magnitude outside supported range")
    return value


def literal_case(raw):
    # Reject executable statements even if they appear after the literal matrices.
    text = re.sub(r"%[^\n]*", "", raw.decode("utf-8-sig")).strip()
    header = re.match(r"function[ \t]+mpc[ \t]*=[ \t]*[A-Za-z]\w*[ \t]*(?:\([ \t]*\))?[ \t]*;?[ \t]*(?:\r?\n|$)", text)
    if not header:
        raise OutsideProfile("expected a literal single-output MATPOWER function")
    pos, fields = header.end(), {}
    while pos < len(text):
        m = re.match(r"\s*", text[pos:])
        pos += m.end()
        if pos == len(text) or text[pos:].strip() in ("end","end;"):
            break
        assignment = re.compile(r"mpc\.(\w+)\s*=\s*").match(text,pos)
        if not assignment:
            raise OutsideProfile("computed case data or unsupported executable statement")
        name, pos = assignment.group(1), assignment.end()
        if name in fields:
            raise OutsideProfile("repeated case field: "+name)
        if name in MATRICES or name in LABELS:
            left,right = ("[","]") if name in MATRICES else ("{","}")
            if text[pos:pos+1]!=left:
                raise OutsideProfile("expected literal block for "+name)
            end=text.find(right,pos+1)
            if end < 0:
                raise OutsideProfile("unterminated block")
            body=text[pos+1:end]
            if name in ("bus","gen","branch"):
                rows=[]
                for line in body.splitlines():
                    for row in line.split(";"):
                        tokens=row.replace(","," ").split()
                        if tokens:
                            rows.append(tuple(number(v) for v in tokens))
                fields[name]=rows
            elif name in MATRICES:
                if re.fullmatch(r"[0-9eE.+,\-;\s]*",body) is None:
                    raise OutsideProfile("nonliteral metadata matrix")
                fields[name]=True
            else:
                if not re.fullmatch(r"(?:\s|;|,|'(?:[^']|'')*')*",body):
                    raise OutsideProfile("nonliteral metadata labels")
                fields[name]=True
            pos=end+1
        elif name=="version":
            m=re.compile(r"'2'").match(text,pos)
            if not m:
                raise OutsideProfile("requires MATPOWER v2")
            fields[name]="2"; pos=m.end()
        elif name=="baseMVA":
            m=NUMBER.match(text,pos)
            if not m:
                raise OutsideProfile("invalid system base")
            fields[name]=number(m.group()); pos=m.end()
        else:
            raise OutsideProfile("unsupported model field: "+name)
        end=re.compile(r"\s*;").match(text,pos)
        if not end:
            raise OutsideProfile("expected literal assignment terminator")
        pos=end.end()
    if not {"version","baseMVA","bus","gen","branch"}.issubset(fields) or fields["baseMVA"]<=0:
        raise OutsideProfile("incomplete case or nonpositive base")
    return fields


def fmt(x):
    return format(x.normalize(),"f") if x else "0"


def policies(case):
    buses={}
    demand=Decimal(0)
    reference=[]
    neg_loads=0
    for b in case["bus"]:
        if len(b)<13 or b[0]<=0 or b[0]!=b[0].to_integral_value() or b[0] in buses:
            raise OutsideProfile("invalid or duplicate bus identifier")
        if b[1] not in (1,2,3):
            raise OutsideProfile("isolated or unsupported type of bus")
        if b[4]<0:
            raise OutsideProfile("negative bus shunt conductance")
        buses[b[0]]=set()
        demand+=b[2]
        neg_loads+=int(b[2]<0)
        if b[1]==3:
            reference.append(b[0])
    if len(reference)!=1:
        raise OutsideProfile("exactly one declared reference bus required")
    inactive=0
    shifted=0
    for b in case["branch"]:
        if len(b)<13 or b[0] not in buses or b[1] not in buses or b[10] not in (0,1):
            raise OutsideProfile("invalid branch endpoint or service flag")
        if b[10]==0:
            inactive+=1
            continue
        if b[2]<0 or b[2]==b[3]==0 or b[8]<0:
            raise OutsideProfile("active branch has negative resistance, zero series impedance or negative tap")
        shifted+=int(b[9]!=0)
        buses[b[0]].add(b[1]); buses[b[1]].add(b[0])
    reached=set()
    work=[reference[0]]
    while work:
        node=work.pop()
        if node not in reached:
            reached.add(node)
            work.extend(buses[node]-reached)
    if len(reached)!=len(buses):
        raise OutsideProfile("multiple energized islands")
    nonref=Decimal(0)
    refs=[]
    offline=0
    for i,g in enumerate(case["gen"],1):
        if len(g)<10 or g[0] not in buses:
            raise OutsideProfile("invalid generator record or bus")
        if g[7]<=0:
            offline+=1
            continue
        if g[0]==reference[0]:
            if g[9]>g[8]:
                raise OutsideProfile("reversed active-power bounds at reference")
            refs.append({"source_row":i,"pg_mw":fmt(g[1]),"pmax_mw":fmt(g[8]),"pmin_mw":fmt(g[9])})
        else:
            nonref+=g[1]
    if not refs:
        raise OutsideProfile("no available unit at declared reference")
    def policy(variable,held):
        maximum=sum((Decimal(g["pmax_mw"]) for g in variable),Decimal(0))
        scheduled=sum((Decimal(g["pg_mw"]) for g in held),Decimal(0))
        upper=nonref+scheduled+maximum
        gap=demand-upper
        return {"flexible_reference_capacity_mw":fmt(maximum),"held_reference_dispatch_mw":fmt(scheduled),
                "generation_upper_bound_mw":fmt(upper),"demand_minus_upper_bound_mw":fmt(gap),
                "minimum_shortage_mw":fmt(max(Decimal(0),gap)),
                "verdict":"certified_shortage" if gap>0 else "inconclusive"}
    return {"status":"assessed","reference_bus":int(reference[0]),"signed_demand_mw":fmt(demand),
            "nonreference_fixed_pg_mw":fmt(nonref),"reference_units":refs,"negative_pd_buses":neg_loads,
            "offline_generators":offline,"inactive_branches":inactive,"active_phase_shifting_branches":shifted,
            "all_reference_flexible":policy(refs,[]),"first_reference_flexible":policy(refs[:1],refs[1:])}


def screen(raw):
    try:
        with localcontext() as context:
            context.prec=80
            context.traps[Inexact]=True
            record=policies(literal_case(raw))
    except (OutsideProfile,DecimalException,UnicodeError) as e:
        record={"status":"unassessed","reason":str(e) or type(e).__name__}
    record["source_sha256"]=hashlib.sha256(raw).hexdigest()
    return record


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",type=Path)
    args=parser.parse_args()
    print(json.dumps(screen(args.case.read_bytes()),indent=2))
