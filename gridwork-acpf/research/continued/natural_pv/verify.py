"""Verify native state association, original unit identities and all comparisons."""
import hashlib
import json
import lzma
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"transfer"))
from verify import canonical, check_pair


def load_data():
    def read(name):
        with lzma.open(HERE/(name+".json.xz"),"rb") as source:
            return json.load(source)
    return read("natural"),read("states")


def verify(ledger,states):
    assert ledger["matpower"]=="1a828c7af590714499284e36ee9c81273388c594"
    assert ledger["pandapower"]=="9860f086ccfa9b3a578b5a7c5c6a536e832fa183"
    assert ledger["pglib"]=="dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3"
    assert ledger["equivalent_source"]=="cb5bf72af9e36ae05dc01fd0298499273fdb2126"
    assert all(hashlib.sha256(canonical(v)).hexdigest()==k for k,v in states.items())
    rows={}
    source={u["source_row"]:u for u in ledger["source_bus101_units"]}
    assert set(source)=={1,2,3,4}
    assert ledger["reference_groups"]==[{"bus":113,"online_source_rows":[12,13,14]}]
    for rec in ledger["attempts"]:
        key=(rec["engine"],rec["enforce"],rec["reverse"])
        assert key not in rows
        s=states[rec["state_sha256"]]
        assert rec["status"]==s["status"]
        rows[key]=s
        if s["status"]=="unavailable":
            assert s["reason"] and s["stage"]==rec["stage"]
        if s.get("units"):
            units=s["units"]
            assert [u["source_row"] for u in units]==([4,3,2,1] if rec["reverse"] else [1,2,3,4])
            assert [u["representation_row"] for u in units]==[1,2,3,4]
            for u in units:
                parent=source[u["source_row"]]
                assert u["active"] and (u["qmin_mvar"],u["qmax_mvar"])==(parent["qmin_mvar"],parent["qmax_mvar"])
        if s["status"]=="assessed" and rec["engine"]=="matpower":
            assert s["all_generator_columns"]==["source_row","representation_row","bus","pg_mw","qg_mvar","qmax_mvar","qmin_mvar","vg_pu","status"]
            full=s["all_generators"]
            assert {g[0] for g in full}==set(range(1,len(full)+1))
            assert [g[1] for g in full]==list(range(1,len(full)+1))
            assert [g[0] for g in full if g[2]==113 and g[8]>0]==[12,13,14]
            assert all(math.isclose(u["q_mvar"],full[u["representation_row"]-1][4],abs_tol=1e-10) for u in s["units"])
        if s["status"]=="assessed":
            assert len(s["units"])==4 and abs(sum(u["q_mvar"] for u in s["units"])-s["q_mvar"]) < 1e-7
    for variant,expected_headroom in ((0,60.0),(1,37.5)):
        limited=rows["direct",1,variant]
        assert limited["status"]=="assessed" and len({u["vg"] for u in source.values()})==1
        target=next(iter(source.values()))["vg"]
        assert limited["vm_pu"][limited["bus_ids"].index(101)] < target-1e-6
        assert math.isclose(sum(u["qmax_mvar"] for u in source.values())-limited["q_mvar"],expected_headroom,abs_tol=1e-6)
    engines=("matpower","direct","equivalent")
    assert set(rows)=={(e,p,v) for e in engines for p in (0,1) for v in (0,1)}
    meta=dict(selected_bus=101,base_mva=ledger["base_mva"],bus_count=ledger["buses"],branch_count=ledger["branches"])
    seen=set()
    for o in ledger["comparisons"]:
        p,e=o["enforce"],o["engine"]
        if o["test"]=="order":
            a,b=rows[e,p,0],rows[e,p,1]
            key=("order",e,p)
        else:
            assert o["test"]=="against_matpower"
            v=o["reverse"]; a,b=rows["matpower",p,v],rows[e,p,v]
            key=(o["test"],e,p,v)
        assert key not in seen
        seen.add(key)
        check_pair(a,b,o,meta)
    assert seen==({("order",e,p) for e in engines for p in (0,1)} |
                  {("against_matpower",e,p,v) for e in engines[1:] for p in (0,1) for v in (0,1)})
    assert set(states)=={r["state_sha256"] for r in ledger["attempts"]}
    return rows


if __name__=="__main__":
    data,states=load_data()
    rows=verify(data,states)
    print("Checked twelve attempt states, source-order and service identity, and fourteen comparisons.")
    for k,v in rows.items():
        print(*k,v["status"],v.get("reason",""))
