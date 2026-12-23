"""Reproduce the sealed research release from pinned, validated source artifacts."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
STUDY = "gridwork-acpf/research/diagnostic_extension/"
REPO = "SufianTA/PowerAgentBench"
REVISION = "574020c715d5a7e201f3069ada3d9d2a181f8cae"
MATPOWER = "1a828c7af590714499284e36ee9c81273388c594"
FILENAME = "Native-Reference-Transfer-Evidence.zip"
SHIPPED = {
    "DATA_SOURCES.md": STUDY+"transfer/DATA_SOURCES.md",
    "LICENSE.txt": "LICENSE",
    "PowerArena_Source_Review.zip": STUDY+"arena_bridge/PowerArena_Source_Review.zip",
    "PowerGrid_Operator_Study.zip": STUDY+"pilot/PowerGrid_Operator_Study.zip",
    "restoration-study.pdf": STUDY+"paper/restoration-study.pdf",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git_bytes(path, reference, checkout="."):
    return subprocess.check_output(["git","-C",str(checkout),"show",reference+":"+path])


def source_artifact(row):
    endpoint = f"repos/{REPO}/actions/artifacts/{row['original_zip_id']}"
    metadata = json.loads(subprocess.check_output(["gh","api",endpoint]))
    declared = row["original_zip_sha256"]
    if (metadata["workflow_run"]["id"] != row["run"] or metadata["name"] != row["original_name"]
            or metadata["digest"] != "sha256:"+declared or metadata["expired"]):
        raise ValueError("Wrong source artifact or workflow for "+endpoint)
    data = subprocess.check_output(["gh","api",endpoint+"/zip"])
    if digest(data) != declared:
        raise ValueError("Downloaded artifact checksum failed for "+endpoint)
    return data


def restore_layout(source, target):
    layout = json.loads((HERE/"native-layout.json").read_bytes())
    with ZipFile(source) as packed, ZipFile(target,"w") as output:
        if packed.namelist() != [item["name"] for item in layout]:
            raise ValueError("Unexpected native evidence members or order")
        for item in layout:
            name = item["name"]
            data = packed.read(name)
            if digest(data) != item["sha256"]:
                raise ValueError("Unexpected native evidence member bytes in "+name)
            details = ZipInfo(name,tuple(item["date_time"]))
            details.create_system = 0
            details.external_attr = item["external_attr"]
            output.writestr(details,data,compress_type=item["compression"],compresslevel=7)


def assemble(mp, destination):
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        for name in ("DATA_SOURCES.md","raw-archive-receipts.json","package_evidence.py"):
            (base/name).write_bytes(git_bytes(STUDY+"transfer/"+name,REVISION))
        inputs, raw = base/"public-inputs", base/"native-archives"
        inputs.mkdir()
        raw.mkdir()
        for case in ("case2848rte","case89pegase"):
            name = case+".m"
            (inputs/name).write_bytes(git_bytes("data/"+name,MATPOWER,mp))
        receipts = json.loads((base/"raw-archive-receipts.json").read_bytes())
        if len(receipts) != 11 or len({r["original_zip_id"] for r in receipts})!=11:
            raise ValueError("Expected eleven distinct sealed Actions artifacts")
        for row in receipts:
            (raw/row["archive_in_bundle"]).write_bytes(source_artifact(row))
        # This pinned study script retains the original French/PEGASE notices,
        # and removes the Polish input matrices from each released Polish ZIP.
        subprocess.run([sys.executable,str(base/"package_evidence.py")],check=True)
        restore_layout(base/FILENAME,destination/FILENAME)
    for name,path in SHIPPED.items():
        (destination/name).write_bytes(git_bytes(path,REVISION))
    # Read Git's canonical bytes, including LF, for the manifest on Windows.
    (destination/"SHA256SUMS").write_bytes(git_bytes(STUDY+"release/SHA256SUMS","HEAD"))
    verify(destination)


def verify(directory):
    manifest = (directory/"SHA256SUMS").read_bytes()
    sealed = git_bytes(STUDY+"release/SHA256SUMS","HEAD")
    if manifest != sealed:
        raise ValueError("Manifest differs from the committed release manifest")
    expected = {name:sha for sha,name in (line.split("  ",1) for line in manifest.decode().splitlines())}
    if set(expected) != set(SHIPPED) | {FILENAME}:
        raise ValueError("Unexpected manifest entries")
    if {p.name for p in directory.iterdir()} != set(expected) | {"SHA256SUMS"}:
        raise ValueError("Release directory contains a missing or unexpected asset")
    for name,sha in expected.items():
        if digest((directory/name).read_bytes()) != sha:
            raise ValueError("Release checksum mismatch: "+name)
    with ZipFile(directory/FILENAME) as archive:
        rows = json.loads(archive.read("archive-manifest.json"))
        for item in rows:
            name = item["archive_in_bundle"]
            data = archive.read("archives/"+name)
            if digest(data) != item["released_sha256"]:
                raise ValueError("Invalid nested archive "+name)
            if "2746wop" in name or name=="polish-control-states.zip":
                with ZipFile(BytesIO(data)) as polish:
                    if any(n.endswith(".mat") or n.endswith("/input.json") for n in polish.namelist()):
                        raise ValueError("Original Polish matrices present in "+name)
    print(f"Verified {len(expected)+1} release assets against committed SHA-256 values.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    p.add_argument("--matpower-checkout",type=Path)
    args=p.parse_args()
    if args.matpower_checkout:
        args.directory.mkdir(exist_ok=False)
        assemble(args.matpower_checkout,args.directory)
    else:
        verify(args.directory)
