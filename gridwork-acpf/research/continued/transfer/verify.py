"""Verify source-aligned transfer comparisons from the archived native state vectors."""
from collections import Counter
import hashlib
import json
import lzma
import math
from pathlib import Path


HERE = Path(__file__).resolve().parent
COHORTS = {"primary": ("case14","case57","case118"), "extension": ("case9","case30","case39")}
VARIANTS = ("original","small_first","large_first")
PAIRS = ((VARIANTS[0],VARIANTS[1]),(VARIANTS[0],VARIANTS[2]),(VARIANTS[1],VARIANTS[2]))
ENGINES = ("matpower","direct","equivalent")
FIELDS = ("from_p_mw","from_q_mvar","to_p_mw","to_q_mvar")


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",",":"), allow_nan=False).encode()


def load():
    def read(name):
        with lzma.open(HERE / (name+".json.xz"), "rb") as source:
            return json.load(source)
    return read("transfer"), read("states")


def check_pair(a, b, rec, panel):
    if a["status"] != "assessed" or b["status"] != "assessed":
        assert rec["status"] == "unassessed"
        return
    ids = a["bus_ids"]
    assert ids == b["bus_ids"] and len(set(ids)) == len(ids) == panel["bus_count"]
    va, vb = a["vm_pu"], b["vm_pu"]
    assert len(va) == len(vb) == len(ids)
    dv = [abs(x-y) for x,y in zip(va,vb)]
    ta, tb = a["terminal_mw_mvar"], b["terminal_mw_mvar"]
    assert len(ta)==len(tb)==panel["branch_count"]
    dt = []
    for left,right in zip(ta,tb):
        assert len(left)==len(right)==4
        dt.extend(abs(x-y)/panel["base_mva"] for x,y in zip(left,right))
    dq = abs(a["q_mvar"]-b["q_mvar"])/panel["base_mva"]
    assert rec["source_bus"]==ids[dv.index(max(dv))]
    r,c=divmod(dt.index(max(dt)),4)
    assert rec["source_branch_row"]==r+1 and rec["terminal_component"]==FIELDS[c]
    assert len(rec["branch_ends"])==2 and all(k in ids for k in rec["branch_ends"])
    assert rec["split_bus"]==panel["selected_bus"]
    values = ((max(dv),"vm"),(max(dt),"terminal"),(dq,"split_bus_q"))
    for value,kind in values:
        assert math.isfinite(value)
        assert math.isclose(value,rec[kind+"_pu"],abs_tol=1e-15,rel_tol=1e-13)
        assert rec[kind+"_decision"]==("exceeds" if value>1e-6 else "within")
    assert rec["status"]==("exceeds" if any(x[0]>1e-6 for x in values) else "within")


def verify(ledger, states):
    assert ledger["matpower"]=="1a828c7af590714499284e36ee9c81273388c594"
    assert ledger["pandapower"]=="9860f086ccfa9b3a578b5a7c5c6a536e832fa183"
    assert ledger["equivalent_source"]=="cb5bf72af9e36ae05dc01fd0298499273fdb2126"
    assert set(ledger["cases"])==set(sum(COHORTS.values(),()))
    assert all(hashlib.sha256(canonical(v)).hexdigest()==k for k,v in states.items())
    counts=Counter()
    stored=set()
    for cohort,names in COHORTS.items():
        for name in names:
            panel=ledger["cases"][name]
            assert panel["cohort"]==cohort
            rows={(r["engine"],r["enforce"],r["variant"]):r for r in panel["attempts"]}
            assert set(rows)=={(e,p,v) for e in ENGINES for p in (0,1) for v in VARIANTS}
            assert len(rows)==len(panel["attempts"])
            for row in rows.values():
                counts[cohort,row["status"]]+=1
                if "selection_reason" not in panel:
                    state=states[row["state_sha256"]]
                    stored.add(row["state_sha256"])
                    assert state["status"]==row["status"]
            if "selection_reason" in panel:
                assert all(r["status"]=="unavailable" for r in rows.values())
                continue
            def state(e,p,v):
                return states[rows[e,p,v]["state_sha256"]]
            pair_keys=set()
            for rec in panel["pairs"]:
                e,p,a,b=rec["engine"],rec["enforce"],rec["left"],rec["right"]
                pair_keys.add((e,p,a,b))
                check_pair(state(e,p,a),state(e,p,b),rec,panel)
            assert pair_keys=={(e,p,a,b) for e in ENGINES for p in (0,1) for a,b in PAIRS}
            assert len(pair_keys)==len(panel["pairs"])
            cross_keys=set()
            for rec in panel["against_matpower"]:
                e,p,v=rec["engine"],rec["enforce"],rec["variant"]
                cross_keys.add((e,p,v))
                check_pair(state("matpower",p,v),state(e,p,v),rec,panel)
            assert cross_keys=={(e,p,v) for e in ENGINES[1:] for p in (0,1) for v in VARIANTS}
            assert len(cross_keys)==len(panel["against_matpower"])
    assert stored==set(states) and sum(counts.values())==108
    for cohort in COHORTS:
        assert sum(n for (c,_),n in counts.items() if c==cohort)==54
    return counts


if __name__=="__main__":
    results=verify(*load())
    print("Checked all 108 attempted combinations, source-state hashes and comparison endpoints.")
    for (cohort,status),count in sorted(results.items()):
        print(cohort,status,count)
