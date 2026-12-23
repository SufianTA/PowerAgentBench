from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from hashlib import sha256
import json
from shutil import copyfile

root=Path(__file__).resolve().parent
package=root/"evidence-release"
sources=root/"native-archives"
release=package/"archives"
release.mkdir(parents=True,exist_ok=True)
receipts=json.loads((root/"raw-archive-receipts.json").read_bytes())
for row in receipts:
    name=row["archive_in_bundle"]
    orig=sources/name
    dest=release/name
    before=sha256(orig.read_bytes()).hexdigest()
    assert before==row["original_zip_sha256"], name
    if "2746wop" in name or name=="polish-control-states.zip":
        with ZipFile(orig) as src, ZipFile(dest,"w",ZIP_DEFLATED,compresslevel=6) as out:
            for info in src.infolist():
                if info.filename.endswith(".mat") or info.filename.endswith("/input.json"): continue
                out.writestr(info,src.read(info))
        row["retained"]="Native outputs, recorded case hashes, receipts and Octave traces; original and modified input matrices excluded"
    else:
        copyfile(orig,dest)
        row["retained"]="Original Actions ZIP including original and modified source matrices"
    row["released_sha256"]=sha256(dest.read_bytes()).hexdigest()
    row["released_bytes"]=dest.stat().st_size
(package/"archive-manifest.json").write_text(json.dumps(receipts,indent=2)+"\n",encoding="utf-8")
readme="""# Native power-flow reference and PV-control transfer evidence

60 study runs, plus six additional French nominal replay states. The 60 study runs comprise 36 on the RTE/PEGASE primary design, 18 on the preregistered Polish winter off-peak follow-up and six on the post-hoc Polish control intervention. Each condition contains native states, native MATPOWER trace, shared HTTP audit receipts, and file/request digests. Source data credits and conditions of reuse are given in DATA_SOURCES.md.

Raw SHA-256 digests, original Actions archive identification, package names and sizes appear in archive-manifest.json. Original French and PEGASE source notices are included. For the Polish benchmark, computed states are retained and original source matrices are retrieved directly from the MATPOWER publisher. The raw files do not authorize engineering or dispatch uses.

Public study and reproduction scripts: https://github.com/SufianTA/PowerAgentBench/tree/gridwork-acpf-solver-v1/gridwork-acpf/research/diagnostic_extension/transfer

With Python 3 and a checkout of the above study, use the following commands from that study folder (substitute the unpacked archive location for EVIDENCE). The Polish original must be the exact case2746wop.m at MATPOWER 8.1 commit 1a828c7af590714499284e36ee9c81273388c594. Inspect its license and original notice at https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/data/case2746wop.m.

    python verify_archives.py ledger.json EVIDENCE/archives
    python restore_polish.py /path/to/case2746wop.m EVIDENCE/archives reconstructed
    python verify_archives.py polish-ledger.json reconstructed
    python verify_intervention.py reconstructed/polish-control-states.zip

States belong to a finite collection of offline benchmarks, not independently sampled utility systems. The exploratory intervention is labeled separately from the 54 prespecified native runs. Engine code, tests and reports remain in the project repository.
"""
(package/"README.md").write_text(readme,encoding="utf-8")
copyfile(root/"DATA_SOURCES.md",package/"DATA_SOURCES.md")
up=package/"public-source"
up.mkdir(exist_ok=True)
for name in ("case2848rte","case89pegase"):
    copyfile(root/"public-inputs"/(name+".m"),up/(name+".m"))
out=root/"Native-Reference-Transfer-Evidence.zip"
with ZipFile(out,"w",ZIP_DEFLATED,compresslevel=7) as archive:
    for entry in sorted(package.rglob("*")):
        if entry.is_file(): archive.write(entry,entry.relative_to(package),compress_type=ZIP_STORED if entry.suffix==".zip" else ZIP_DEFLATED)
with ZipFile(out) as archive:
    assert archive.testzip() is None
print(out.resolve(),out.stat().st_size,sha256(out.read_bytes()).hexdigest())
