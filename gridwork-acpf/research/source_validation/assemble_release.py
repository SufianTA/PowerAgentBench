"""Assemble the two pinned product binaries and compact, derived engineering receipts."""
import argparse
import hashlib
import shutil
from pathlib import Path
from zipfile import ZipFile, ZipInfo

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
PRODUCTS={
    "decomposition/PowerGrid_Terminal_Attribution.zip":"29f474c8b807fe09e4b8a92b8e93c157f1f8a694d2dd4c813a89aeb7452e36b4",
    "transformer/PowerGrid_Metered_Solver_v1.0.0.zip":"72f208aefa0189bc07dca059f73c692285741d33fe15bf50c1fe318cafe0b4d0",
}
EVIDENCE={
    "transformer":("README.md","PROTOCOL.md","FRENCH_FOLLOWUP.md","ABLATION.md","KIT.md","ledger.json","ablation.json"),
    "decomposition":("README.md","PROTOCOL.md","PRECISION.md","ledger.json","hosted-derived.json","independent-census.json","precision-control.json"),
    "native":("README.md","PROTOCOL.md","SOURCE_CREDITS.md","SOURCE_START_PROTOCOL.md","BOUND_DIAGNOSTIC.md","summary.json","source-start-summary.json","bounds-summary.json"),
    "oracle":("README.md","PROTOCOL.md","results.json","rows.csv.gz"),
    "catalog":("README.md","PROTOCOL.md","catalog.json","exploratory.json","qualified_reader/RELEASE.md","qualified_reader/qualification.json"),
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(out):
    out.mkdir(exist_ok=False)
    for filename,pinned in PRODUCTS.items():
        src=HERE/filename
        if sha(src)!=pinned:
            raise ValueError("qualified product differs: "+filename)
        shutil.copyfile(src,out/src.name)
    assets={k:(HERE/k).read_bytes() for k in ("README.md","RELEASE.md")}
    for section,files in EVIDENCE.items():
        for name in files:
            assets[section+"/"+name]=(HERE/section/name).read_bytes()
    assets["LICENSE"]=(REPO/"LICENSE").read_bytes()
    with ZipFile(out/"PowerGrid_Source_Validation_Evidence.zip","x") as z:
        for name,data in sorted(assets.items()):
            zi=ZipInfo(name,date_time=(2026,12,23,0,0,0))
            zi.create_system=3
            zi.external_attr=0o100644<<16
            z.writestr(zi,data)
    manifest="".join(sha(p)+"  "+p.name+"\n" for p in sorted(out.iterdir()))
    (out/"SHA256SUMS.txt").write_bytes(manifest.encode())
    print(manifest)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output",type=Path)
    main(ap.parse_args().output)
