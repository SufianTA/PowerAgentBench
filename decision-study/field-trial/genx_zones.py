"""Duplicate only gas resource names and preserve every numerical cell and zone."""
import csv
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import numpy as np
from GenX.tool_logic.diurnal_generation import diurnal_by_tech


def analyze(root,arm):
    with (root/"power.csv").open() as f: rows=list(csv.reader(f))
    names,zones=rows[:2]
    idx=[i for i,n in enumerate(names) if n.lower().endswith("natural_gas_combined_cycle")]
    assert len(idx)>=2 and len({zones[i] for i in idx}) == len(idx)
    with (root/"time_weights.csv").open() as f: weights=np.array([float(r["Weight"]) for r in csv.DictReader(f)])
    ztot={}
    with TemporaryDirectory() as tmp:
        base=Path(tmp)/"results/results_p1";base.mkdir(parents=True)
        shutil.copyfile(root/"time_weights.csv",base/"time_weights.csv")
        for mode in ("original","unique_cc","duplicate_cc"):
            header=list(names)
            for i in idx:
                if mode=="unique_cc": header[i]="z"+zones[i]+"_gas_cc_new"
                elif mode=="duplicate_cc": header[i]="gas_cc_new"
            with (base/"power.csv").open("w",newline="") as f:
                w=csv.writer(f);w.writerow(header);w.writerows(rows[1:])
            tot={}
            for z in sorted({zones[i] for i in idx}|{"all"}):
                chosen=[i for i in idx if z=="all" or zones[i]==z]
                physical=np.array([sum(float(r[j]) for j in chosen) for r in rows[3:]])
                expect=np.array([np.average(physical[t::24],weights=weights[t::24]) for t in range(24)])
                got=diurnal_by_tech(tmp,1,z)
                gases=np.array(got["Natural Gas"]) if "Natural Gas" in got else np.zeros(24)
                other=np.array(got["Other"]) if "Other" in got else np.zeros(24)
                t=int(np.argmax(abs(gases-expect)))
                tot[z]={"hour":t,"reference_mw":float(expect[t]),"reported_gas_mw":float(gases[t]),"other_mw":float(other[t]),"max_abs_error_mw":float(abs(gases-expect).max())}
                if mode!="duplicate_cc" or arm=="candidate": assert np.allclose(gases,expect,rtol=1e-10,atol=1e-7)
            ztot[mode]=tot
        if arm=="stock": assert ztot["duplicate_cc"]["all"]["max_abs_error_mw"]>1.
    print("ALIAS_RESULT",arm,json.dumps(ztot))
if __name__=="__main__": analyze(Path(sys.argv[1]),sys.argv[2])
