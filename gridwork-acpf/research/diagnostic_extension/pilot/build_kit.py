"""Create the offline operator-study ZIP from the exact v1.0.0 reviewer."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

PINNED = {
    "audit.py": "16bea2fded067add85d70a17d552945ae0ddc9f7ea1e35d3d577b4bc2a89535e",
    "adapter_review/review.py": "fdeb82387992c783d3292280b72574e7a9df04ed5efed2ebf81e2c3e00f4ead3",
    "regulation_audit/check.py": "48e19b387b2d26adeb5fac72676609c5c74e7652b9619cbb51fb85145628e79b",
    "LICENSE": "ff9add31be2dffc9043cedd970a2deb95c14c28eccb9668ce6eafaa9ea48eb0b",
}
PILOT = ("README.md","study.py","pilot.py","rehearsal_forms.py","rehearsal-cases.json","rehearse.py","test_pilot.py")

def normalized(path):
    return path.read_bytes().replace(b"\r\n", b"\n")

def build(root, license_path, target):
    src=Path(__file__).resolve().parent
    entries={name:normalized(src/name) for name in PILOT}
    for name,expected in PINNED.items():
        contents=normalized(license_path if name=="LICENSE" else root/name)
        if sha256(contents).hexdigest()!=expected:raise ValueError(f"Reviewer v1.0.0 content mismatch in {name}")
        entries[name if name=="LICENSE" else "reviewer/"+name]=contents
    entries["CONTENTS.sha256"]="".join(f"{sha256(data).hexdigest()}  {name}\n" for name,data in sorted(entries.items())).encode()
    with ZipFile(target,"x",ZIP_STORED) as z:
        for name,data in sorted(entries.items()):
            item=ZipInfo(name,date_time=(2026,12,23,0,0,0))
            item.create_system=3
            item.external_attr=0o100644<<16
            z.writestr(item,data)
    return sha256(target.read_bytes()).hexdigest()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reviewer_root",type=Path)
    p.add_argument("license",type=Path)
    p.add_argument("zip",type=Path)
    args=p.parse_args()
    print(build(args.reviewer_root,args.license,args.zip))
