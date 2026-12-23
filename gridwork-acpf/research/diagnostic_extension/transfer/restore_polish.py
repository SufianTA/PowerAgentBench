"""Reconstruct compact Polish input matrices from the pinned upstream case and restore private replay ZIPs."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from screen import matrix
from verify_archives import canonical_digest


def restore(upstream, archive_dir, output):
    original = upstream.read_bytes()
    raw = {"version":"2","baseMVA":100.0}
    for key,n in (("bus",13),("gen",10),("branch",13)):
        raw[key] = [row[:n] for row in matrix(original,key)]
    output.mkdir(parents=True,exist_ok=True)
    for archive_file in sorted(archive_dir.glob("*.zip")):
        if not ("case2746wop" in archive_file.name or archive_file.name == "polish-control-states.zip"):
            continue
        dest = output/archive_file.name
        if dest.exists(): raise FileExistsError(dest)
        with ZipFile(archive_file) as src, ZipFile(dest,"x",ZIP_DEFLATED,compresslevel=6) as final:
            for info in src.infolist():
                final.writestr(info,src.read(info))
            if "stratum.json" in src.namelist():
                s=json.loads(src.read("stratum.json"))
                if sha256(original).hexdigest()!=s["metadata"]["source_file_sha256"]:
                    raise ValueError("Read the pinned MATPOWER source identified by the stratum")
                percent=s["metadata"]["load_percent"]
                treatments={r["treatment"]:(r.get("changed_q_rows_1based",[]),r["source_case_sha256"])
                            for r in s["cells"]}
                controls={t: [(n,-1e7,1e7) for n in indices] for t,(indices,digest) in treatments.items()}
                hashes={t:digest for t,(indices,digest) in treatments.items()}
            else:
                s=json.loads(src.read("intervention.json"))
                percent=s["load_percent"]
                controls={t["treatment"]:[(g["row"],g["new_qmin"],g["new_qmax"]) for g in t["source_rows"]]
                          for t in s["conditions"]}
                hashes={t["treatment"]:t["cells"][0]["source_case_sha256"] for t in s["conditions"]}
            for treatment,edits in controls.items():
                case=deepcopy(raw)
                for row in case["bus"]:
                    row[2]*=percent/100
                    row[3]*=percent/100
                for n,lo,hi in edits:
                    case["gen"][n-1][3],case["gen"][n-1][4]=hi,lo
                if canonical_digest(case)!=hashes[treatment]:
                    raise ValueError("Reconstructed matrix hash differs: "+treatment)
                final.writestr(treatment+"/input.json",json.dumps(case,separators=(",",":")))
        print("Validated upstream source and reconstructed inputs for "+archive_file.name)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("matpower_source",type=Path);p.add_argument("archives",type=Path);p.add_argument("out",type=Path)
    args=p.parse_args();restore(args.matpower_source,args.archives,args.out)
