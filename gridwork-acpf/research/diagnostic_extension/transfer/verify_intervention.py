"""Check the six counterfactual state/receipt digests and its local and global witnesses."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile
from verify_archives import canonical_digest, check_pair


def verify(archive):
    with ZipFile(archive) as z:
        data=json.loads(z.read("intervention.json"))
        baseline=json.loads(z.read("original/input.json"))
        for c in data["conditions"]:
            t=c["treatment"]
            src=json.loads(z.read(t+"/input.json"))
            wanted=deepcopy(baseline)
            for e in c["source_rows"]:
                gen=wanted["gen"][e["row"]-1]
                assert gen[7]>0 and gen[0]==e["bus"] and gen[4]==e["old_qmin"] and gen[3]==e["old_qmax"]
                gen[3],gen[4]=e["new_qmax"],e["new_qmin"]
            assert src==wanted
            states=[]
            for r in c["cells"]:
                prefix=t+"/"+r["engine"]
                st=json.loads(z.read(prefix+".state.json"))
                rec=json.loads(z.read(prefix+".http.json"))
                assert canonical_digest(src)==r["source_case_sha256"]
                assert canonical_digest(st)==r["state_sha256"]
                assert canonical_digest({"case":src,"profile":"qlim","solution":st})==r["http_request_sha256"]==rec["request_sha256"]
                assert rec["decision"]==r["decision"]
                if r["engine"]=="matpower":
                    assert sha256(z.read(prefix+".native.json.trace.txt")).hexdigest()==r["native_transcript_sha256"]
                states.append(st)
            check_pair(src,states,c["pair"])
            delta=abs(states[0]["branch_to_mva"][2982][1]-states[1]["branch_to_mva"][2982][1])
            assert delta==c["row2983_q_gap_mvar"]
    print("Verified six native intervention states and receipts, bound mutations and branch/voltage maxima.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("archive",type=Path)
    verify(p.parse_args().archive)
