"""Aggregate all registered cells, evaluate prospective predictions, and plot paired materiality."""
import argparse
import base64
import json
from math import log10
from pathlib import Path
from xml.sax.saxutils import escape
import zlib

CASES=("case2848rte","case89pegase")
LOADS=(98,100,102)
TREATMENTS=("basic","original_qlim","widened_qlim")

def compile_ledger(paths):
    src={}
    for path in paths:
        row=json.loads(path.read_bytes())
        key=(row["metadata"]["case"],row["metadata"]["load_percent"])
        if key in src: raise ValueError("Duplicate stratum")
        src[key]=row
    design={(n,v) for n in CASES for v in LOADS}
    if set(src)!=design: raise ValueError(f"Missing or extra strata: {design.symmetric_difference(src)}")
    for key,row in src.items():
        expected={(tr,en) for tr in TREATMENTS for en in ("matpower","powergrid")}
        if len(row["cells"])!=6 or {(r["treatment"],r["engine"]) for r in row["cells"]}!=expected:
            raise ValueError(f"Missing native run in {key}")
        if len(row["pairs"])!=3 or {r["treatment"] for r in row["pairs"]}!=set(TREATMENTS):
            raise ValueError(f"Missing native comparison in {key}")
    def pair(key,tr):
        return next(p for p in src[key]["pairs"] if p["treatment"]==tr)
    def mp(key,tr):
        return next(c for c in src[key]["cells"] if c["treatment"]==tr and c["engine"]=="matpower")
    def complete(key,tr):
        return pair(key,tr)["statuses"]==["converged","converged"]
    def french(key):
        if not all(complete(key,t) for t in TREATMENTS[1:]): return None
        orig,wide=[mp(key,t) for t in TREATMENTS[1:]]
        return (orig["native_reference_trace"]["switches"]==[19,2578]
                and not wide["native_reference_trace"]["switches"]
                and pair(key,"original_qlim")["material"] and not pair(key,"widened_qlim")["material"])
    def peg(key):
        if not all(complete(key,t) for t in TREATMENTS[1:]): return None
        return (not mp(key,"original_qlim")["native_reference_trace"]["switches"] and
                not pair(key,"original_qlim")["material"] and not src[key]["matpower_before_vs_after"]["material"])
    nominal=("case2848rte",100)
    p1=french(nominal)
    if p1 is not None:
        p1=p1 and abs(mp(nominal,"widened_qlim")["bus19"]["pg_mw"]-12)<=1e-5
    predictions={"P1_French_nominal_reproduction":{"nominal":p1},
        "P2_French_exact_mechanism_outside_nominal":{str(v):french(("case2848rte",v)) for v in (98,102)},
        "P3_all_basic_pairs_converge_and_agree":{f"{c}_{v}":
          (not pair((c,v),"basic")["material"] if complete((c,v),"basic") else False) for c,v in sorted(src)},
        "P4_PEGASE_null_transfer":{str(v):peg(("case89pegase",v)) for v in LOADS}}
    return {"predictions":predictions,"voltage_threshold_pu":1e-4,"terminal_component_threshold_pu":1e-3,
            "strata":[src[k] for k in sorted(src)]}

def chart(data):
    """Alternative to finite-value imputation: a missing pair gets an explicit dash."""
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 970 585">',
         '<title>Native differences before and after widening the reference reactive range</title>',
         '<desc>Rows show grids and load percentages; each circle shows maximum voltage magnitude difference on a log axis. Horizontal line joins the original and widened Q-limit conditions. See the data table for branch component differences.</desc>',
         '<rect width="100%" height="100%" fill="#fff"/>',
         '<g font-family="system-ui, sans-serif" fill="#152a36">',
         '<text x="36" y="45" font-size="23" font-weight="650">Does the reference-limit effect transfer?</text>',
         '<text x="36" y="77" font-size="15">Maximum bus-voltage difference between native MATPOWER 8.1 and PowerGrid, pu.</text>',
         '<circle cx="46" cy="113" r="6" fill="#9a3d27"/><text x="62" y="119" font-size="14">Original limits</text>',
         '<path d="M222 105 l8 8 -8 8 -8 -8z" fill="#086a64"/><text x="239" y="119" font-size="14">Widen original reference only</text>']
    def x(v):return 241+max(0,min(14,log10(max(v,1e-15))+15))*47
    for e in (-15,-13,-11,-9,-7,-5,-3,-1):
        xx=x(10**e)
        svg.append(f'<path d="M{xx:.2f} 155 V465" stroke="#d3dcd9"/><text x="{xx:.2f}" y="490" font-size="13" text-anchor="middle">1e{e}</text>')
    xx=x(1e-4)
    svg.append(f'<path d="M{xx:.1f} 150 V466" stroke="#454545" stroke-dasharray="5 5"/><text x="{xx:.1f}" y="145" font-size="12" text-anchor="middle">Voltage cutoff</text>')
    for index,s in enumerate(data["strata"]):
        y=185+50*index
        n=s["metadata"]["case"]; v=s["metadata"]["load_percent"]
        label=(n+"  ·  "+str(v)+"%")
        svg.append(f'<text x="36" y="{y+5}" font-size="15">{escape(label)}</text>')
        vals=[next(p for p in s["pairs"] if p["treatment"]==t).get("max_vm_pu") for t in TREATMENTS[1:]]
        if all(a is not None for a in vals):
            a,b=map(x,vals)
            svg.append(f'<path d="M{a:.2f} {y-4} L{b:.2f} {y+4}" stroke="#8c9b99" stroke-width="2"/>')
        for j,val in enumerate(vals):
            if val is None:
                svg.append(f'<text x="{232-13*j}" y="{y+5}" fill="#a84724">–</text>')
            elif j==0:svg.append(f'<circle cx="{x(val):.2f}" cy="{y-4}" r="5.5" fill="#9a3d27"/>')
            else:svg.append(f'<path d="M{x(val):.2f} {y-3} l7 7 -7 7 -7 -7z" fill="#086a64"/>')
    svg+=['<text x="36" y="531" font-size="13">Load multiplier applies to all scheduled P and Q demands. A paired state can still have an indeterminate source audit.</text>',
          '<text x="36" y="554" font-size="13">Values less than 1e-15 pu share the left boundary. Missing pairs are labeled separately.</text></g></svg>']
    return "\n".join(svg)+"\n"

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("inputs",type=Path);p.add_argument("output",type=Path);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    ledger=compile_ledger(a.inputs.rglob("stratum.json"))
    raw=(json.dumps(ledger,indent=2,allow_nan=False)+"\n").encode()
    (a.output/"ledger.json").write_bytes(raw)
    (a.output/"voltage-transfer.svg").write_text(chart(ledger),encoding="utf-8")
    for s in ledger["strata"]:
        print("TRANSFER_RESULT "+json.dumps({"metadata":s["metadata"],"pairs":s["pairs"],
            "native":[[r["treatment"],r["engine"],r["status"],r.get("decision"),r.get("native_reference_trace"),r.get("bus19",{}).get("pg_mw")] for r in s["cells"]],
            "native_self_effect":s["matpower_before_vs_after"]},allow_nan=False))
    print("TRANSFER_PREDICTIONS "+json.dumps(ledger["predictions"]))
    body=base64.b64encode(zlib.compress(raw,9)).decode()
    for i in range(0,len(body),1000):print(f"TRANSFER_LEDGER {i:08d} {body[i:i+1000]}")
if __name__=="__main__":main()
