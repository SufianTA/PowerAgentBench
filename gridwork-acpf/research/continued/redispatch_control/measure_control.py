"""Run native converters on the serialized OPF-derived fixed-PF cases."""

import base64
import gzip
import importlib.util
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED

import numpy as np
from scipy.io import loadmat

HERE=Path(__file__).resolve().parent
from verify import summarize
from witness import validate
PEER=HERE.parent/"parallel_reference"
sys.path.insert(0,str(PEER))
spec=importlib.util.spec_from_file_location("rts73_reference_runner",PEER/"measure.py")
native=importlib.util.module_from_spec(spec);spec.loader.exec_module(native)
from transfer import canonical_case,encode,sha


def collect():
    out=Path(os.environ["STUDY_DIR"])
    orig=Path(os.environ["PGLIB_DIR"])/"pglib_opf_case73_ieee_rts.m"
    original_header=orig.read_text(encoding="utf-8").partition("function mpc = ")[0]
    d={"runner":os.environ["GITHUB_SHA"],"run_id":os.environ["GITHUB_RUN_ID"],
       "pglib":"dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3","matpower":"1a828c7af590714499284e36ee9c81273388c594",
       "pandapower":"9860f086ccfa9b3a578b5a7c5c6a536e832fa183","source_sha256":sha(orig.read_bytes()),
       "original_attribution":original_header,"opf_status":json.loads((out/"opf-status.json").read_bytes()),
       "derived_input_hashes":{},"observations":[]}
    if not d["opf_status"]["success"]:return d
    d.update(json.loads((out/"witness.json").read_bytes()))
    if not d["checks"]["passes"]:return d
    for reverse in (0,1):
        name="rts73_redispatched"+("_reverse" if reverse else "")
        d["derived_input_hashes"][name+".m"]=sha((out/(name+".m")).read_bytes())
        src=loadmat(out/f"input-{reverse}.mat",simplify_cells=True)
        case=canonical_case(src["mpc"]);rows=np.array(src["order"],dtype=int)
        for limits in (0,1):
            mp=json.loads((out/f"pf-{reverse}-{limits}.json").read_bytes())
            if mp["status"]=="assessed":
                raw=loadmat(out/f"pf-{reverse}-{limits}.mat",simplify_cells=True)
                r=raw["r"]; assert np.array_equal(rows,raw["order"])
                refs=r["bus"][r["bus"][:,1]==3,0].astype(int).tolist()
                mp.update(state=native.source_state(r["bus"],r["branch"],r["gen"],rows),active_reference_bus=refs[0] if len(refs)==1 else None)
            for arm in ("matpower","direct","parallel"):
                record=mp if arm=="matpower" else native.run(case,rows,limits,arm)
                record.update(arm=arm,limits=limits,reverse=reverse)
                d["observations"].append(record)
    return d


def dump_artifact(name,data):
    Path(name).write_bytes(data)
    b=base64.b64encode(data).decode()
    for start in range(0,len(b),2500):
        print("REDISPATCH_DATA",name,start,b[start:start+2500])


if __name__=="__main__":
    d=collect()
    s=summarize(d)
    Path("endpoints.json").write_bytes((json.dumps(s,indent=2,allow_nan=False)+"\n").encode())
    dump_artifact("evidence.json.gz",gzip.compress(encode(d),mtime=0))
    if d["derived_input_hashes"]:
        folder=Path(os.environ["STUDY_DIR"])
        with ZipFile("PowerGrid_RTS73_Redispatch_Cases.zip", "x") as z:
            names={n:folder/n for n in d["derived_input_hashes"]}
            names["PGLIB_LICENSE.txt"]=HERE/"PGLIB_LICENSE.txt"
            names["README.md"]=HERE/"CASE_GUIDE.md"
            for n,path in sorted(names.items()):
                info=ZipInfo(n,(1980,1,1,0,0,0));info.create_system=3;info.external_attr=0o100644<<16
                info.compress_type=ZIP_DEFLATED
                z.writestr(info,path.read_bytes())
        dump_artifact("PowerGrid_RTS73_Redispatch_Cases.zip",Path("PowerGrid_RTS73_Redispatch_Cases.zip").read_bytes())
