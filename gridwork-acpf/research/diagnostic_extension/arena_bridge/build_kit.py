"""Build the offline directory archive with the original MIT license and no third-party dependencies."""
import argparse
import hashlib
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
GRID = HERE.parents[2]
TARGET = "gridwork-acpf/research/diagnostic_extension/arena_bridge/"
CORE = ("audit.py","regulation_audit/check.py","adapter_review/review.py","arena/identity.py",
        "research/adapter_revision_trial/hosted_rts/compare_hosted_rts.py")
PROGRAM = ("bridge.py","literal.py","example.py","test_bridge.py")
LAUNCH = """import runpy
import sys
from pathlib import Path
folder = Path(__file__).resolve().parent / 'gridwork-acpf/research/diagnostic_extension/arena_bridge'
sys.path.insert(0, str(folder))
runpy.run_path(str(folder / {module!r}), run_name='__main__')
"""


def build(out):
    files = {"LICENSE":(GRID.parent/"LICENSE").read_bytes(),
             "README.md":(HERE/"README.md").read_bytes(),
             "historical-measured.json":(HERE/"historical-measured.json").read_bytes()}
    for relative in CORE:
        files["gridwork-acpf/"+relative] = (GRID/relative).read_bytes()
    for relative in PROGRAM:
        files[TARGET+relative] = (HERE/relative).read_bytes()
    for entry, module in (("review-export.py","bridge.py"), ("make-example.py","example.py")):
        files[entry] = LAUNCH.format(module=module).encode()
    files = {k:v.replace(b"\r\n", b"\n") for k,v in files.items()}
    files["CONTENTS.sha256"] = "".join(hashlib.sha256(data).hexdigest()+"  "+name+"\n"
         for name,data in sorted(files.items())).encode()
    with ZipFile(out,"x",compression=ZIP_STORED) as z:
        for name,data in sorted(files.items()):
            info=ZipInfo(name,date_time=(2026,12,23,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            z.writestr(info,data)
    return hashlib.sha256(out.read_bytes()).hexdigest()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    opt=p.parse_args()
    print(build(opt.output))
