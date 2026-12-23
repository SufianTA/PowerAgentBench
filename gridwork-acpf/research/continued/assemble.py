"""Build the tagged source/evidence, tested driver, maintainer kit and exact public case inputs."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PDF = "PowerGrid_Reactive_Capability_Study.pdf"
DRIVER = "PowerGrid_PV_Capability_Kit.zip"
PATCHES = "PowerGrid_Converter_Conformance_Kit.zip"
REPAIRS = "PowerGrid_Converter_Repair_Kit.zip"
PINS = {
    REPAIRS:"4f0ad0bb41fdf50237cd17848fe44789becd33bd4abc95658c220ce7d072a706",
    PDF:"ee8158dad11dbe1f62588e2118eb6f4be9498c402b1365cad70c90c19b351a37",
    DRIVER:"68b3f50ec50eedbe52dba6cb6e414c92582218505c579adc4bda5c40f4472cab",
    PATCHES:"17f9f7ce46bb3a8e6bd179769a8aa911a39481d00ca4b312a819d08a01265c14",
}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name,path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def manifest(files):
    return "".join(sha(buf)+"  "+name+"\n" for name,buf in sorted(files.items())).encode()


def zip_files(path, files):
    files["CONTENTS_SHA256.txt"] = manifest(files)
    with ZipFile(path,"x") as archive:
        for name,body in sorted(files.items()):
            entry = ZipInfo(name,date_time=(2026,12,23,0,0,0))
            entry.external_attr=0o100644<<16
            entry.create_system=3
            entry.compress_type=ZIP_DEFLATED
            archive.writestr(entry,body)


def build(out):
    out.mkdir(exist_ok=False)
    load("build_driver",HERE/"aggregate/build_kit.py").build(out/DRIVER)
    shutil.copyfile(HERE/"identity/kit"/PATCHES,out/PATCHES)
    shutil.copyfile(HERE/"census/natural/kit"/REPAIRS,out/REPAIRS)
    shutil.copyfile(HERE/PDF,out/PDF)
    for name,pin in PINS.items():
        if sha((out/name).read_bytes())!=pin:
            raise ValueError("File differs from qualified bytes: "+name)
    license_bytes=(REPO/"LICENSE").read_bytes()
    files={"LICENSE":license_bytes}
    listed=subprocess.check_output(["git","ls-files","-z","--",str(HERE.relative_to(REPO))],cwd=REPO)
    suffixes={".py",".m",".md",".json",".csv",".txt",".xz",".gz",".npz",".mat",".patch",".diff"}
    for raw in listed.split(b"\0"):
        if raw:
            path=REPO/raw.decode("utf-8")
            if path.suffix in suffixes:
                files[path.relative_to(HERE).as_posix()]=path.read_bytes()
    zip_files(out/"PowerGrid_Capability_Evidence.zip",files)
    inputs=load("reference_inputs",HERE/"reference/inputs.py")
    ledger=(HERE/"reference/native.json").read_bytes()
    expected={r["name"]:r["source_sha256"] for r in json.loads(ledger)["records"]}
    cases={"native-matpower.json":ledger,"LICENSE":license_bytes,"README.md":(HERE/"TRY_CASES.md").read_bytes()}
    for q in inputs.LOADS:
        for order in inputs.ORDERS:
            name=inputs.case_name(q,order)
            source=inputs.case_bytes(q,order)
            if sha(source)!=expected[name]:
                raise ValueError("Reference input mismatch: "+name)
            if q==30 and source!=(HERE/"powerio/fixtures"/(name+".m")).read_bytes():
                raise ValueError("Hosted candidate bytes differ")
            cases[name+".m"]=source
    zip_files(out/"PowerArena_Reactive_Sharing_Cases.zip",cases)
    (out/"SHA256SUMS.txt").write_bytes(manifest({p.name:p.read_bytes() for p in out.iterdir()}))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    build(parser.parse_args().output)
