"""Build a deterministic, standard-library-only portable terminal attribution kit."""
import argparse
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZipInfo

HERE=Path(__file__).resolve().parent
MDIR="gridwork-acpf/research/source_validation/decomposition"
BRIDGE_KIT="gridwork-acpf/research/source_validation/catalog/qualified_reader/PowerArena_Source_Review_Bus_Names_v1.1.0.zip"
BRIDGE_SHA="2b3e422e5f3f69495e2dd651b202480adcec747155f49dbf307da93f97cffddf"
PROGRAMS=("decompose.py","arena_pair.py","make_pair.py","test_decompose.py","test_arena_pair.py","precision.py","test_precision.py")
ENTRIES={"compare-export.py":"arena_pair.py","compare-states.py":"decompose.py","make-example.py":"make_pair.py"}


def build(root,output):
    kit=root/BRIDGE_KIT
    if hashlib.sha256(kit.read_bytes()).hexdigest()!=BRIDGE_SHA:
        raise ValueError("expected the qualified source-binding bridge")
    with ZipFile(kit) as z:
        files={n:z.read(n) for n in z.namelist() if n.startswith("gridwork-acpf/") or n in ("LICENSE","review-export.py")}
    for name in PROGRAMS:
        files[MDIR+"/"+name]=(HERE/name).read_bytes().replace(b"\r\n",b"\n")
    files["PRECISION.md"]=(HERE/"PRECISION.md").read_bytes().replace(b"\r\n",b"\n")
    files["README.md"]=(HERE/"README.md").read_bytes().replace(b"\r\n",b"\n")
    for name,mod in ENTRIES.items():
        files[name]=("import runpy, sys\nfrom pathlib import Path\n"
                     f"folder=Path(__file__).resolve().parent / '{MDIR}'\n"
                     "sys.path.insert(0,str(folder))\n"
                     f"runpy.run_path(str(folder/'{mod}'),run_name='__main__')\n").encode()
    with ZipFile(output,"x") as z:
        for name,body in sorted(files.items()):
            entry=ZipInfo(name,date_time=(2026,12,23,0,0,0))
            entry.create_system=3
            entry.external_attr=0o100644<<16
            z.writestr(entry,body)
    return hashlib.sha256(output.read_bytes()).hexdigest()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--repo-root",type=Path,default=HERE.parents[3])
    a=p.parse_args()
    print(build(a.repo_root,a.output))
