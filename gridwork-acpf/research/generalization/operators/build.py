"""Build byte-stable portable original-source branch-operator diagnostics from the repository."""
import argparse
import hashlib
from pathlib import Path
from zipfile import ZipFile,ZipInfo

HERE=Path(__file__).resolve().parent
FILES=("operators.py","uncertainty.py","test_operators.py","test_uncertainty.py","controls.py",
       "native_operator.py","README.md","UNCERTAINTY.md","PROTOCOL.md","ledger.json","uncertainty-stress.json")


def build(root,out):
    grid=root/"gridwork-acpf"
    src={n:HERE/n for n in FILES}
    for n,rel in (("measure.py","research/adapter_revision_trial/upstream/measure.py"),
                  ("transformer.py","research/source_validation/transformer/transformer.py"),
                  ("requirements.txt","research/source_validation/transformer/requirements.txt")):
        src[n]=grid/rel
    src["LICENSE"]=root/"LICENSE"
    blobs={name:p.read_bytes().replace(b"\r\n",b"\n") for name,p in src.items()}
    blobs["SHA256SUMS.txt"]="".join(hashlib.sha256(content).hexdigest()+"  "+name+"\n"
                              for name,content in sorted(blobs.items())).encode()
    with ZipFile(out,"x") as z:
        for name,body in sorted(blobs.items()):
            entry=ZipInfo(name,date_time=(2026,12,23,0,0,0))
            entry.create_system=3
            entry.external_attr=0o100644<<16
            z.writestr(entry,body)
    return hashlib.sha256(out.read_bytes()).hexdigest()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("zip",type=Path)
    p.add_argument("--root",type=Path,default=HERE.parents[3])
    args=p.parse_args();print(build(args.root,args.zip))
