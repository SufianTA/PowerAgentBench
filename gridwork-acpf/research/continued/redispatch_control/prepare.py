"""Freeze two literal, attributed fixed-PF inputs from the measured native OPF state."""

import json
import os
from pathlib import Path
import re
import sys

import numpy as np
from scipy.io import loadmat

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"transfer"))
from transfer import canonical_case,encode,sha
from witness import validate


def replace_matrix(text,name,rows):
    numeric="\n"+"\n".join("    "+" ".join(format(float(x),".17g") for x in r)+";" for r in rows)+"\n"
    pat=rf"(?m)^(mpc\.{name}\s*=\s*\[)(.*?)(\];)"
    text,n=re.subn(pat,lambda match:match[1]+numeric+match[3],text,count=1,flags=re.DOTALL)
    if n!=1:
        raise ValueError("matrix missing: "+name)
    return text


def main():
    out=Path(os.environ["STUDY_DIR"])
    source=Path(os.environ["PGLIB_DIR"])/"pglib_opf_case73_ieee_rts.m"
    status=json.loads((out/"opf-status.json").read_bytes())
    if not status["success"]:
        return
    original=canonical_case(loadmat(out/"source.mat",simplify_cells=True)["mpc"])
    data=loadmat(out/"witness.mat",simplify_cells=True)
    bus,gen,branch=[data[n] for n in ("bus","gen","branch")]
    state={"bus_ids":bus[:,0].astype(int).tolist(),"vm":bus[:,7].tolist(),"va":bus[:,8].tolist(),
        "branches":branch[:,:2].astype(int).tolist(),"terminal":branch[:,13:17].tolist(),
        "gen_bus":gen[:,0].astype(int).tolist(),"gen":gen[:,1:3].tolist()}
    receipt=validate(original,state)
    (out/"witness.json").write_bytes(encode({"original":original,"state":state,"checks":receipt})+b"\n")
    if not receipt["passes"]:
        return
    before=source.read_text(encoding="utf-8")
    if sha(source.read_bytes())!="fe8f15a2391e2c92138b712d146b04c038f0727e8e9220e1c6065507ea12a22c":
        raise ValueError("unexpected original byte identity")
    starts={r[0]:r[7] for r in bus}
    new_bus=np.asarray(original["bus"],dtype=float)
    new_gen=np.asarray(original["gen"],dtype=float)
    new_bus[:,7:9]=bus[:,7:9]
    on=new_gen[:,7]>0
    new_gen[on,1:3]=gen[on,1:3]
    new_gen[on,5]=[starts[n] for n in new_gen[on,0]]
    group=np.flatnonzero(new_gen[:,0]==101)
    assert list(group)==[0,1,2,3]
    for rev in (0,1):
        name="rts73_redispatched"+("_reverse" if rev else "")
        order=np.arange(len(new_gen))
        if rev: order[group]=order[group][::-1]
        note=("% DERIVED FIXED-DISPATCH CONTROL. Original: power-grid-lib/pglib-opf commit\n"
              "% dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3, pglib_opf_case73_ieee_rts.m.\n"
              "% Original dataset credit and IEEE copyright appear above; CC BY 4.0.\n"
              "% Changed by the PowerGrid contributor project: MATPOWER 8.1 AC OPF (MIPS);\n"
              "% bus VM/VA, online PG/QG and VG are set to the verified OPF witness.\n")
        if rev: note+="% Bus-101 generator rows and associated generation costs are reversed.\n"
        text=before.replace("function mpc = pglib_opf_case73_ieee_rts",note+"function mpc = "+name,1)
        text=replace_matrix(text,"bus",new_bus)
        text=replace_matrix(text,"gen",new_gen[order,:])
        if rev: text=replace_matrix(text,"gencost",np.asarray(original["gencost"])[order,:])
        (out/(name+".m")).write_bytes(text.encode("utf-8"))


if __name__=="__main__": main()
