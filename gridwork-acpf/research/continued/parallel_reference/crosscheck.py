"""Compare independently collected RTS-73 receipts, aligning generator rows by identity."""

import argparse
import gzip
import json
import lzma
from pathlib import Path


def run(ours_path, paired_index, paired_states):
    ours=json.loads(gzip.decompress(ours_path.read_bytes()))
    foreign=json.loads(lzma.decompress(paired_index.read_bytes()))
    states=json.loads(lzma.decompress(paired_states.read_bytes()))
    assert ours["source_sha256"]==foreign["source_sha256"]
    ref={(r["engine"],r["enforce"],r["reverse"]):r for r in foreign["attempts"]}
    fresh={}
    for r in ours["observations"]:
        arm=r["arm"]
        if arm=="parallel":
            continue
        old=ref[arm,r["limits"],r["reversed"]]
        assert r["input_hash"]==old["case_sha256"]
        assert old["status"]==r["status"]
        if r["status"]!="assessed":
            continue
        old_state=states[old["state_sha256"]]
        a=r["state"]
        assert a["bus_ids"]==old_state["bus_ids"]
        # Octave JSON rounds the last decimal on some platforms.
        vm=max(abs(x-y) for x,y in zip(a["vm"],old_state["vm_pu"],strict=True))
        terminals=max(abs(x-y) for new,old in zip(a["terminal"],old_state["terminal_mw_mvar"],strict=True)
                      for x,y in zip(new,old,strict=True))
        assert vm<1e-13 and terminals<1e-10
        record={"vm_pu":vm,"terminal_mw_or_mvar":terminals}
        if "all_generators" in old_state:
            rows=sorted(old_state["all_generators"],key=lambda p:p[0])
            assert [g[2] for g in rows]==a["gen_bus"]
            unit=max(abs(x-y) for new,old in zip(a["gen"],rows,strict=True) for x,y in zip(new,old[3:5],strict=True))
            assert unit<1e-9
            record["unit_mw_or_mvar"]=unit
        fresh[f"{arm}-{r['limits']}-{r['reversed']}"]=record
    return fresh


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paired_index",type=Path)
    parser.add_argument("paired_states",type=Path)
    args=parser.parse_args()
    measured=run(Path(__file__).with_name("states.json.gz"),args.paired_index,args.paired_states)
    print(json.dumps(measured,indent=2))
