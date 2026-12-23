"""Registered six-network transfer panel. Run through the Python CLI and a live HTTP server."""
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np
import scipy
from scipy.io import loadmat, savemat

CASES = ("case10ba","case74ds","case1197","case59","case2737sop","case2848rte")
PROFILES = ("basic","qlim")
PRODUCT = Path(os.environ["PANEL_PRODUCT"]).resolve()
MP = Path(os.environ["MATPOWER_ROOT"]).resolve()
OUT = Path(os.environ.get("PANEL_OUTPUT_DIR","panel-out")).resolve()
SCRIPT = Path(__file__).resolve().with_name("native.m")
PIN = "571a76e99246320b1a9867d1fe520ca9ec88a4eb"
sys.path.insert(0,str(PRODUCT))
from system.test_server import running_server

def dump(path, value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")

def encode(value):
    return json.dumps(value,separators=(",",":"),sort_keys=True,allow_nan=False).encode()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def exe(cmd, env=None, body=None, timeout=120):
    return subprocess.run(cmd, env={**os.environ,**(env or {})},input=body,capture_output=True,timeout=timeout)

def octave(name, mode, snapshot, profile="", output=None):
    env = {"PANEL_CASE":name,"PANEL_MODE":mode,"PANEL_INPUT":str(snapshot),
           "PANEL_PROFILE":profile,"PANEL_OUTPUT":str(output or "")}
    return exe(["octave-cli","--quiet",str(SCRIPT)],env)

def git(directory, *args):
    return subprocess.run(["git","-C",str(directory),*args],capture_output=True,text=True).stdout.strip()

def source(snapshot):
    mat = loadmat(snapshot,struct_as_record=False,squeeze_me=False)["mpc"][0,0]
    case = {"version":"2","baseMVA":float(mat.baseMVA.item())}
    for name, width in (("bus",13),("gen",10),("branch",13)):
        case[name] = np.asarray(getattr(mat,name))[:,:width].tolist()
    if "dcline" in mat._fieldnames:
        case["dcline"] = mat.dcline.tolist()
    for g in case["gen"]:
        if g[3] == math.inf: g[3] = "+inf"
        if g[4] == -math.inf: g[4] = "-inf"
        # Pmax/Pmin are retained for source fidelity; neither AC PF consumes
        # those columns in its scheduled-injection equations.
        if g[8] == math.inf: g[8] = "+inf"
        if g[9] == -math.inf: g[9] = "-inf"
    return case

def post(port, case, state, profile):
    payload = encode({"case":case,"solution":state,"profile":profile})
    request = Request(f"http://127.0.0.1:{port}/api/regulation-audit",payload,{"Content-Type":"application/json"})
    try: response = urlopen(request,timeout=100)
    except HTTPError as exc: response = exc
    with response:
        code, verdict = response.status, json.load(response)
    if verdict.get("request_sha256") != sha(payload):
        raise ValueError("Missing HTTP receipt or mismatched request digest")
    return code,verdict

def evaluate(port, name, profile, engine, case, snapshot, prefix):
    row = {"case":name,"profile":profile,"engine":engine,"source_case_sha256":sha(encode(case))}
    stamp = time.perf_counter()
    try:
        if engine == "matpower":
            path = prefix.with_suffix(".native.json")
            run = octave(name,"solve",snapshot,profile,path)
            state = json.loads(path.read_bytes()) if path.exists() else None
        else:
            run = exe([sys.executable,str(PRODUCT/"run.py"),"-","--profile",profile],body=encode(case))
            envelope = json.loads(run.stdout) if run.stdout.strip() else {}
            if envelope.get("input_sha256") and envelope["input_sha256"] != row["source_case_sha256"]:
                raise ValueError("CLI source digest mismatch")
            state = envelope.get("solution")
        row.update(seconds=round(time.perf_counter()-stamp,4),exit_code=run.returncode)
        if state is None:
            row.update(status="engine_error",reason=run.stderr.decode(errors="replace")[-850:])
            return row,None
        row.update(iterations=state.get("iterations"),native_status=state.get("status"),
                   reason=state.get("reason",state.get("message")))
        if not state.get("converged"):
            row["status"] = "nonconverged"
            return row,None
        dump(prefix.with_suffix(".state.json"),state)
        row["status"] = "converged"
    except subprocess.TimeoutExpired:
        row.update(status="timeout",seconds=round(time.perf_counter()-stamp,4))
        return row,None
    except (ValueError,OSError,TypeError) as err:
        row.update(status="engine_error",reason=str(err),seconds=round(time.perf_counter()-stamp,4))
        return row,None
    try:
        code,report = post(port,case,state,profile)
        dump(prefix.with_suffix(".http.json"),report)
        row.update(http=code,decision=report.get("decision"),failing_checks=report.get("failing_checks"),
                   http_reason=report.get("reason"),http_request_sha256=report["request_sha256"],
                   pv_checked=report.get("pv_checked"),pv_violations=report.get("pv_violations"),
                   worst_witnesses=report.get("witnesses",[])[:2],max_residuals=report.get("max_residuals"))
    except (ValueError,OSError,TypeError) as err:
        row["http_error"] = str(err)
    return row,state

def compare(case,a,b):
    idx = [int(r[0]) for r in case["bus"] if int(r[1])!=4]
    refs = []
    for st in (a,b):
        byid = dict(zip(st["bus_ids"],zip(st["vm_pu"],st["va_deg"],strict=True),strict=True))
        if len(byid)!=len(st["bus_ids"]) or set(byid)!={int(r[0]) for r in case["bus"]}:
            raise ValueError("Incomplete case bus identities")
        refs.append(byid)
    voltage = {i:abs(refs[0][i][0]-refs[1][i][0]) for i in idx}
    bus = max(idx,key=voltage.get)
    powers = {}
    for side in ("from","to"):
        field = "branch_"+side+"_mva"
        if len(a[field])!=len(case["branch"]) or len(b[field])!=len(case["branch"]):
            raise ValueError("Incomplete branch data")
        gap = abs(np.asarray(a[field])-np.asarray(b[field]))/case["baseMVA"]
        ix,col = np.unravel_index(np.argmax(gap),gap.shape)
        powers[side] = (float(gap[ix,col]),int(ix)+1,"Q" if col else "P")
    side = max(powers,key=lambda k:powers[k][0])
    angle = []
    for line in case["branch"]:
        f,t = int(line[0]),int(line[1])
        if line[10]<=0 or f not in voltage or t not in voltage: continue
        diff = (refs[0][f][1]-refs[0][t][1])-(refs[1][f][1]-refs[1][t][1])
        angle.append(abs(math.remainder(math.radians(diff),2*math.pi)))
    d,row,component = powers[side]
    return {"max_vm_pu":voltage[bus],"bus":bus,"max_terminal_component_pu":d,
            "branch_row":row,"branch_end":side,"component":component,
            "max_relative_branch_angle_rad":max(angle,default=0),
            "material":voltage[bus]>1e-4 or d>1e-3}

def run_pair(port, name, profile, case, snap, directory):
    cells,states=[],[]
    for engine in ("matpower","powergrid"):
        prefix = directory/(name+"-"+profile+"-"+engine)
        row,state = evaluate(port,name,profile,engine,case,snap,prefix)
        cells.append(row); states.append(state)
    pair = {"case":name,"profile":profile,"statuses":[r["status"] for r in cells],
            "decisions":[r.get("decision") for r in cells]}
    if all(st is not None for st in states):
        pair.update(compare(case,*states))
    return cells,pair

def rank(pair):
    s=pair["statuses"]; d=pair["decisions"]
    if all(v=="converged" for v in s) and len(set(d))>1: return (1,0)
    if pair.get("material"): return (2,-pair["max_vm_pu"])
    if (s[0]=="converged") != (s[1]=="converged"): return (3,0)
    if d==["inconsistent","inconsistent"]: return (4,0)
    return (5,-pair.get("max_vm_pu",-1))

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    metadata = {"product":git(PRODUCT,"rev-parse","HEAD"),"matpower":git(MP,"rev-parse","HEAD"),
                "python":sys.version,"numpy":np.__version__,"scipy":scipy.__version__,
                "operating_system":platform.platform(),
                "octave":exe(["octave-cli","--version"]).stdout.decode().splitlines()[0]}
    if metadata["product"]!=PIN or metadata["matpower"]!="1a828c7af590714499284e36ee9c81273388c594":
        raise ValueError("Wrong source/product pins")
    cells,pairs,sources = [],[],{}
    with TemporaryDirectory() as tmp, running_server(Path(tmp)/"service.sqlite") as port:
        for name in CASES:
            snap = OUT/(name+".mat")
            regex = "(^|[^[:alnum:]_])"+name+"([^[:alnum:]_]|$)"
            prior = git(PRODUCT.parent,"grep","-i","-l","-E",regex,PIN,"--","gridwork-acpf",".github/workflows")
            sources[name] = {"source_sha256":sha((MP/"data"/(name+".m")).read_bytes()),"prior_name_matches":prior.splitlines()}
            exp = octave(name,"export",snap)
            try:
                if exp.returncode: raise ValueError(exp.stderr.decode()[-1000:])
                case = source(snap)
                dump(OUT/(name+".json"),case)
            except (OSError,ValueError,TypeError) as exc:
                for profile in PROFILES:
                    for engine in ("matpower","powergrid"):
                        cells.append({"case":name,"profile":profile,"engine":engine,"status":"source_error","reason":str(exc)})
                    pairs.append({"case":name,"profile":profile,"statuses":["source_error"]*2,"decisions":[None]*2})
                continue
            sources[name].update(base_mva=case["baseMVA"],buses=len(case["bus"]),generators=len(case["gen"]),
                                 branches=len(case["branch"]),case_sha256=sha(encode(case)))
            for profile in PROFILES:
                rows,pair = run_pair(port,name,profile,case,snap,OUT)
                cells.extend(rows); pairs.append(pair)
                print("PAIR "+json.dumps(pair,allow_nan=False),flush=True)
    hardest=min(pairs,key=rank)
    result = {"metadata":metadata,"sources":sources,"cells":cells,"pairs":pairs,
              "hardest":{"tier":rank(hardest)[0],"pair":hardest}}
    dump(OUT/"panel.json",result)
    import base64, gzip
    encoded = base64.b64encode(gzip.compress(encode(result),mtime=0)).decode()
    for offset in range(0,len(encoded),1200):
        print(f"PANEL_LEDGER {offset:08d} {encoded[offset:offset+1200]}",flush=True)
    print("PANEL_SUMMARY "+json.dumps({"sources":sources,"hardest":result["hardest"],"cells":[
        [r["case"],r["profile"],r["engine"],r["status"],r.get("decision"),r.get("reason")] for r in cells]}),flush=True)
    if len(cells)!=24: raise AssertionError("Incomplete panel ledger")

if __name__=="__main__": main()
