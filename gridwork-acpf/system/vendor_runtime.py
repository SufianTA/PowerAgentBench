"""Package a pinned Pyodide runtime and checksum-verified numeric wheels for offline use."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

VERSION = "0.27.7"
URL = f"https://cdn.jsdelivr.net/pyodide/v{VERSION}/full/"


def download(path, name, expected=None):
    with urlopen(URL + name, timeout=90) as response:
        data = response.read()
    digest = hashlib.sha256(data).hexdigest()
    if expected and expected != digest:
        raise ValueError("Pyodide upstream wheel checksum mismatch for " + name)
    (path / name).write_bytes(data)
    return name, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("web_root", type=Path)
    args = parser.parse_args()
    target = args.web_root / "vendor" / "pyodide"
    target.mkdir(parents=True, exist_ok=True)
    files = {}
    name, sha = download(target, "pyodide-lock.json")
    files[name] = sha
    specs = json.loads((target / name).read_bytes())["packages"]
    wanted = {}
    def collect(pkg):
        if pkg in wanted:
            return
        rec = specs[pkg]
        wanted[pkg] = (rec["file_name"], rec["sha256"])
        for dep in rec["depends"]:
            collect(dep)
    for package in ("numpy", "scipy"):
        collect(package)
    downloads = [(n,None) for n in ("pyodide.js","pyodide.asm.js","pyodide.asm.wasm","python_stdlib.zip")]
    downloads.extend(wanted.values())
    with ThreadPoolExecutor(max_workers=4) as pool:
        files.update(pool.map(lambda pair: download(target,*pair), downloads))
    (target/"ready.json").write_text(json.dumps({"version":VERSION,"upstream":URL,"files":files},indent=2))


if __name__ == "__main__":
    main()
