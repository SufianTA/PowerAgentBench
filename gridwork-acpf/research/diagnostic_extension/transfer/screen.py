"""Test the registered secondary screening rule without running another power flow."""
import argparse
import hashlib
import json
from pathlib import Path
import re

def matrix(data, name):
    stripped=re.sub(r"%[^\n]*","",data.decode())
    match=re.search(r"mpc\."+name+r"\s*=\s*\[(.*?)\]\s*;",stripped,re.S)
    if not match: raise ValueError("Expected named literal matrix "+name)
    return [[float(v) for v in row.split()] for row in match[1].split(";") if row.strip()]

def screen(data, source_dir):
    rows=[]
    for s in data["strata"]:
        meta=s["metadata"]; name=meta["case"]
        raw=(source_dir/(name+".m")).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=meta["source_file_sha256"]:raise ValueError("Original model changed")
        refs=[int(b[0]) for b in matrix(raw,"bus") if b[1]==3]
        matches=[(i,g) for i,g in enumerate(matrix(raw,"gen"),1) if g[7]>0 and int(g[0]) in refs]
        if len(refs)!=1 or len(matches)!=1:raise ValueError("Single-machine reference required for this screen")
        i,g=matches[0]
        basic=next(r for r in s["cells"] if r["engine"]=="matpower" and r["treatment"]=="basic")
        qlim=next(r for r in s["cells"] if r["engine"]=="matpower" and r["treatment"]=="original_qlim")
        pair=next(r for r in s["pairs"] if r["treatment"]=="original_qlim")
        row={"case":name,"load_percent":meta["load_percent"],"source_reference":refs[0],"generator_row_1based":i,
             "qmin_mvar":g[4],"qmax_mvar":g[3],"source_file_sha256":meta["source_file_sha256"]}
        if basic["status"]=="converged" and qlim["status"]=="converged":
            q=basic["reference_output"]["qg_mvar"];eps=meta["base_mva"]*1e-6
            pred=bool(q>g[3]+eps or q<g[4]-eps)
            observed=bool(qlim["native_reference_trace"]["switches"])
            row.update(basic_reference_q_mvar=q,epsilon_mvar=eps,predict_switch=pred,actual_switch=observed,
                       switch_screen_correct=pred==observed,paired_material=pair.get("material"),
                       conditional_material_correct=pair.get("material") if observed else None)
        rows.append(row)
    return rows

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("ledger",type=Path)
    p.add_argument("source_directory",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    rows=screen(json.loads(a.ledger.read_bytes()),a.source_directory)
    a.out.write_text(json.dumps(rows,indent=2,allow_nan=False)+"\n")
    print("SCREEN_RESULT "+json.dumps(rows,allow_nan=False))
