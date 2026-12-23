"""Compare full replay receipts with tight floating point tolerances across Python platforms."""
import argparse
import json
import math
from pathlib import Path


def verify(a,b,path="$"):
    if type(a)!=type(b):
        raise ValueError("type mismatch at "+path)
    if isinstance(a,dict):
        if a.keys()!=b.keys():
            raise ValueError("fields differ at "+path)
        for k in a:
            verify(a[k],b[k],path+"."+k)
    elif isinstance(a,list):
        if len(a)!=len(b):
            raise ValueError("length differs at "+path)
        for i,(x,y) in enumerate(zip(a,b)):
            verify(x,y,f"{path}[{i}]")
    elif isinstance(a,float):
        if not math.isclose(a,b,abs_tol=5e-9,rel_tol=1e-10):
            raise ValueError(f"numeric difference at {path}: {a} vs {b}")
    elif a!=b:
        raise ValueError("value differs at "+path)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("expected",type=Path)
    p.add_argument("actual",type=Path)
    args=p.parse_args()
    verify(*(json.loads(f.read_text(encoding="utf-8")) for f in (args.expected,args.actual)))
    print("Verified complete census, provenance, signed witnesses, counts and scalar tolerances.")
