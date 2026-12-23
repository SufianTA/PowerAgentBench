"""Fixed-method supplement: a same-source valid reference at the other AC root."""
import argparse
import copy
import random
from pathlib import Path
from generate import B, T, VM, VA, P, Q, change, digest, emit, network, reorder

def build():
    rows=[]
    def add(group,low,edits):
        c,s=network("fork",low); ref_case,r=network("fork",not low)
        if c!=ref_case:raise ValueError("Same-source requirement failed")
        s=copy.deepcopy(s)
        for field,d in edits:change(s,field,d)
        if len(rows)%2==0:reorder(s)
        if len(rows)%3==0:reorder(r)
        rows.append(({"case":c,"profile":"basic","solution":s,"reference":r,"reference_case_sha256":digest(c)},
                     {"network":"fork","decision":"inconsistent" if edits else "accepted",
                      "stratum":group,"candidate_root":"low" if low else "high","reference_root":"high" if low else "low",
                      "reference_kind":"bound","planted_fields":[f for f,_ in edits]}))
    singles=[(B(99,VM),.024),(B(99,VA),1.7),(T(2,"to",P),7.2),(T(2,"from",Q),-5.),
             (T(2,"to",Q),8.),(B(35,P),3.88)]
    for i,e in enumerate(singles):add("common_single",bool(i%2),[e])
    for i,e in enumerate([(B(873,VM),.018),(B(873,VA),1.3),(B(35,Q),5.),(T(1,"from",Q),-3.4)]):
        add("missing_value_single",bool(i%2),[e])
    add("common_joint",False,[(B(99,VM),.014),(B(99,VA),-.9)])
    add("common_joint",True,[(T(2,"from",P),2.7),(T(2,"to",Q),-3.1)])
    add("clean",True,[]);add("clean",False,[])
    random.Random(438338).shuffle(rows)
    data=[];key=[]
    for i,(r,k) in enumerate(rows,1):
        uid=f"R{i:02d}";data.append(dict(id=uid,**r));key.append(dict(id=uid,**k))
    return data,key

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args()
    rows,key=build();emit(a.output/'cross_root_inputs.json',rows);emit(a.output/'cross_root_key.json',key)
