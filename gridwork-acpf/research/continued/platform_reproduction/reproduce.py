"""Rehearse the released capability kit from two downloaded public archives."""
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from urllib.request import Request, urlopen
from zipfile import ZipFile


TAG = "powergrid-reactive-capability-v1.2.0"
RELEASE = "https://github.com/SufianTA/PowerAgentBench/releases/download/" + TAG + "/"
PINS = {"PowerGrid_PV_Capability_Kit.zip": "68b3f50ec50eedbe52dba6cb6e414c92582218505c579adc4bda5c40f4472cab",
        "PowerGrid_Capability_Evidence.zip": "b368b11f01807e9b4bff89c1853e38af3d0a470e3717a572e405d642435ed4b4"}
UPSTREAM = "9860f086ccfa9b3a578b5a7c5c6a536e832fa183"
MEMBERS = {"equivalent.py","pv_groups.py","test_equivalent.py","example.json","README.md","LICENSE",
           "gridwork_projection.py","SHA256SUMS.txt"}
LIMITS = {"vm_pu":1e-8,"va_deg":1e-6,"branch_mw_mvar":1e-5,"source_p_mw":1e-5,"source_q_mvar":1e-5}
ROOT = Path(os.environ["DELIVERY_OUT"]).resolve()
KIT = ROOT / "kit"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def download(name):
    request = Request(RELEASE + name, headers={"User-Agent":"PowerGrid-release-reproduction"})
    with urlopen(request,timeout=60) as handle:
        data=handle.read()
    if sha(data)!=PINS[name]:
        raise ValueError("Published asset digest mismatch: "+name)
    path=ROOT/name
    path.write_bytes(data)
    return path


def run(report, cmd, label, cwd, target=None):
    completed=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    print(label,completed.returncode,flush=True)
    (ROOT/(label+".log")).write_bytes(completed.stdout+b"\n"+completed.stderr)
    entry={"command":label,"exit_code":completed.returncode}
    report["commands"].append(entry)
    if completed.returncode:
        entry["error_excerpt"]=(completed.stdout+b"\n"+completed.stderr).decode("utf-8","replace")[-1600:]
        raise RuntimeError(label+" failed")
    if target:
        (ROOT/target).write_bytes(completed.stdout)
    return completed.stdout.decode("utf-8","replace"),completed.stderr.decode("utf-8","replace")


def original_matrix(text,name):
    block=re.search(r"mpc\."+name+r"\s*=\s*\[(.*?)\];",text,re.S)
    if not block:
        raise ValueError("Missing archived literal "+name)
    return [[float(x) for x in row.split()] for row in block[1].split(";") if row.strip()]


def comparison(out,ref,case,profile):
    assert out["schema"]=="powergrid.pv-equivalent.1" and out["profile"]==profile and ref["success"]
    assert out["source_sha256"]==sha(json.dumps(case,sort_keys=True,allow_nan=False,separators=(",",":")).encode())
    state=out["state"]
    assert state["converged"] and state["bus_ids"]==[int(r[0]) for r in ref["bus"]]==[1,2]
    assert [int(x) for x in case["branch"][0][:2]]==ref["terminal"][:2]
    assert len(state["branch_from_mva"])==len(state["branch_to_mva"])==1
    expected=[r[0] for r in ref["gen"]]
    gens=out["source_generators"]
    assert [r["source_row_1based"] for r in gens]==[1,2,3] and [r["bus"] for r in gens]==expected
    assert [r["native_input_row_1based"] for r in gens]==[1,2,2]
    assert [r["online"] for r in gens]==[True,True,True]
    assert [r["origin"] for r in gens]==["native","scheduled P and range-allocated Q","scheduled P and range-allocated Q"]
    assert len(out["pv_controls"])==1 and out["pv_controls"][0]["mode"]==("upper_limit" if profile=="q-limits" else "at_target")
    def gap(left,right):
        values=[abs(x-y) for x,y in zip(left,right,strict=True)]
        assert all(math.isfinite(v) for v in values)
        return max(values)
    delta={"vm_pu":gap(state["vm_pu"],[r[4] for r in ref["bus"]]),
           "va_deg":gap(state["va_deg"],[r[5] for r in ref["bus"]]),
           "branch_mw_mvar":gap(state["branch_from_mva"][0]+state["branch_to_mva"][0],ref["terminal"][2:]),
           "source_p_mw":gap([r["p_mw"] for r in gens],[r[1] for r in ref["gen"]]),
           "source_q_mvar":gap([r["q_mvar"] for r in gens],[r[2] for r in ref["gen"]])}
    assert all(v<=LIMITS[k] for k,v in delta.items()),delta
    return {"source_sha256":out["source_sha256"],"native_literal_sha256":ref["source_sha256"],
            "converter_sha256":out["converter_sha256"],"equivalent_sha256":out["equivalent_sha256"],
            "measured_gen_rows":gens,"bus_vm_pu":state["vm_pu"],"bus_va_deg":state["va_deg"],
            "branch_from_mw_mvar":state["branch_from_mva"][0],"branch_to_mw_mvar":state["branch_to_mva"][0],
            "mode":out["pv_controls"][0]["mode"],"max_abs_difference":delta}


def measure(report):
    kitpath=download("PowerGrid_PV_Capability_Kit.zip")
    archivepath=download("PowerGrid_Capability_Evidence.zip")
    with ZipFile(kitpath) as z:
        assert len(z.namelist())==len(MEMBERS) and set(z.namelist())==MEMBERS
        manifest={n:h for h,n in [line.split("  ",1) for line in z.read("SHA256SUMS.txt").decode().splitlines()]}
        assert set(manifest)==MEMBERS-{"SHA256SUMS.txt"}
        assert all(sha(z.read(n))==h for n,h in manifest.items())
        z.extractall(KIT)
    report["kit_members_sha256"]=manifest
    case=json.loads((KIT/"example.json").read_bytes())
    with ZipFile(archivepath) as z:
        native=json.loads(z.read("reference/native.json"))
        literal=z.read("powerio/fixtures/q30_ab.m")
    assert set(case)=={"version","baseMVA","bus","branch","gen"}
    text=literal.decode("ascii")
    assert case["version"]=="2" and "mpc.version = '2';" in text
    assert case["baseMVA"]==100 and "mpc.baseMVA = 100;" in text
    for name in ("bus","gen","branch"):
        assert original_matrix(text,name)==case[name]
    report["matpower_revision"]=native["matpower_revision"]
    report["matpower_original_run"]=native["workflow_run"]
    report["source_matrices_verified"]=True
    venv=ROOT/"venv"
    run(report,[sys.executable,"-m","venv",str(venv)],"create-venv",ROOT)
    exe=str(venv/("Scripts/python.exe" if os.name=="nt" else "bin/python"))
    run(report,[exe,"-m","pip","install","pandapower @ git+https://github.com/e2nIEE/pandapower.git@"+UPSTREAM],
        "install-pinned-pandapower",KIT)
    code=("import json,sys,platform,importlib.metadata as m;"
          "print(json.dumps({'python':sys.version,'machine':platform.machine(),'packages':{n:m.version(n) for n in "
          "['pip','pandapower','numpy','scipy','pandas']},'vcs':json.loads(m.distribution('pandapower').read_text('direct_url.json'))['vcs_info']}))")
    env,_=run(report,[exe,"-c",code],"inspect-environment",KIT)
    report["runtime"]=json.loads(env)
    assert report["runtime"]["vcs"]["commit_id"]==UPSTREAM
    _,stderr=run(report,[exe,"-m","unittest","discover","-v"],"run-distributed-tests",KIT)
    count=re.search(r"Ran (\d+) tests?",stderr)
    assert count and int(count[1])>0 and re.search(r"^OK\s*$",stderr,re.M)
    report["unit_tests"]=int(count[1])
    for label,mode,flag in (("limited","q-limits",["--limits"]),("basic","basic",[])):
        output=label+"-result.json"
        run(report,[exe,"pv_groups.py","example.json",*flag],"run-"+label,KIT,output)
        matches=[r for r in native["records"] if r["name"]=="q30_ab" and bool(r["enforce_q_lims"])==bool(flag)]
        assert len(matches)==1 and matches[0]["source_sha256"]==sha(literal)
        report["profiles"][mode]=comparison(json.loads((ROOT/output).read_bytes()),matches[0],case,mode)


if __name__=="__main__":
    ROOT.mkdir(exist_ok=False,parents=True)
    report={"release_tag":TAG,"assets":PINS,"runner":os.environ.get("RUNNER_OS"),"platform":platform.platform(),
            "image_os":os.environ.get("ImageOS"),"image_version":os.environ.get("ImageVersion"),
            "workflow_run":os.environ.get("GITHUB_RUN_ID"),"harness_revision":os.environ.get("GITHUB_SHA"),
            "thresholds":LIMITS,"commands":[],"profiles":{},"status":"failed"}
    try:
        measure(report)
        report["status"]="passed"
    finally:
        (ROOT/"receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
