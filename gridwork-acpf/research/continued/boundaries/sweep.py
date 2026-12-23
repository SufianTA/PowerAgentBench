"""Measure both sides of the analytically predicted voltage-control transitions."""
import base64
import hashlib
import inspect
import json
import math
import os
from pathlib import Path
import sys
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"aggregate"))
from experiment import case_bytes, literal_case, native

TARGET = 1.04
Q0 = 400*(TARGET**2-math.sqrt(TARGET**2-.1**2))
MODELS = {"small-first":("AB","stock",5), "large-first":("BA","stock",40), "equivalent":("AB","equivalent",45)}


def predict(load, width):
    total = min(width,max(-width,load+Q0))
    a = (1+math.sqrt(1-4*(.01-(total-load)/400)))/2
    return {"vm_pu":math.hypot(a,.1),"va_deg":math.degrees(math.atan2(.1,a)), "total_q":total,
            "terminal":[-40.,400*(1-a),40.,400*(a*a+.01-a)],
            "mode":"lower" if load+Q0 < -width else "upper" if load+Q0 > width else "target"}


def sweep():
    from pandapower.converter.pypower.from_ppc import from_ppc
    rows=[]
    for boundary,(_,_,halfwidth) in MODELS.items():
        for side in (-1,1):
            for offset in (-.02,.02):
                load=-Q0+side*halfwidth+offset
                for model,(order,arm,width) in MODELS.items():
                    case=literal_case(case_bytes(0,order))
                    case["bus"][1][3]=load
                    r={"boundary":boundary,"side":side,"offset_mvar":offset,"model":model,"load_mvar":load}
                    try:
                        r.update(status="solved",readings=native(case,order,True,arm))
                    except Exception as exc:
                        r.update(status="unavailable",reason=f"{type(exc).__name__}: {exc}")
                    rows.append(r)
    return {"run":os.environ.get("GITHUB_RUN_ID"),"commit":os.environ.get("GITHUB_SHA"),
            "converter_sha256":hashlib.sha256(Path(inspect.getfile(from_ppc)).read_bytes()).hexdigest(),"rows":rows}


def verify(receipt):
    rows=receipt["rows"]
    expected_keys={(b,s,d,m) for b in MODELS for s in (-1,1) for d in (-.02,.02) for m in MODELS}
    if len(rows)!=36 or {(r["boundary"],r["side"],r["offset_mvar"],r["model"]) for r in rows}!=expected_keys:
        raise ValueError("incomplete sweep")
    counts={"matched":0,"disagreed":0,"unavailable":0}
    peak_voltage=0
    for r in rows:
        load=-Q0+r["side"]*MODELS[r["boundary"]][2]+r["offset_mvar"]
        if abs(load-r["load_mvar"])>1e-10:
            raise ValueError("changed boundary")
        if r["status"]!="solved":
            counts["unavailable"]+=1
            continue
        x=predict(load,MODELS[r["model"]][2])
        y=r["readings"]
        dv=abs(y["vm_pu"]-x["vm_pu"])
        peak_voltage=max(peak_voltage,dv)
        mode="target" if abs(y["vm_pu"]-TARGET)<=1e-8 else "lower" if y["vm_pu"]>TARGET else "upper"
        match=(mode==x["mode"] and dv<=1e-8 and abs(y["va_deg"]-x["va_deg"])<=1e-6
               and abs(y["total_q"]-x["total_q"])<=1e-5
               and max(abs(a-b) for a,b in zip(y["terminal"],x["terminal"],strict=True))<=1e-5)
        counts["matched" if match else "disagreed"]+=1
    return {"counts":counts,"peak_voltage_difference_pu":peak_voltage,
            "predicted_qd_intervals_mvar":{name:[-Q0-h,-Q0+h] for name,(_,_,h) in MODELS.items()}}


if __name__=="__main__":
    if sys.argv[1]=="measure":
        data=(json.dumps(sweep(),indent=2,allow_nan=False)+"\n").encode()
        Path(sys.argv[2]).write_bytes(data)
        print("BOUNDARY_DATA "+base64.b64encode(zlib.compress(data,9)).decode())
    else:
        print(json.dumps(verify(json.loads(Path(sys.argv[2]).read_bytes())),indent=2))
