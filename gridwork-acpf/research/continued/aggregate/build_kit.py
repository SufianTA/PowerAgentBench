"""Build the portable equivalent driver with the fork's exact source-identity projection."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


HERE = Path(__file__).resolve().parent


def build(destination):
    repo = HERE.parents[3]
    prior = HERE.parents[1] / "adapter_revision_trial/upstream/measure.py"
    text = prior.read_text(encoding="utf-8")
    functions = {n.name: ast.get_source_segment(text,n) for n in ast.parse(text).body
                 if isinstance(n, ast.FunctionDef) and n.name in ("element_at","project")}
    if len(functions) != 2:
        raise ValueError("expected source row and terminal orientation helpers")
    projection = '"""Copied by build_kit.py from adapter_revision_trial/upstream/measure.py."""\nimport numpy as np\n\n'
    projection += "\n\n".join(functions[name] for name in ("element_at","project")) + "\n"
    names = ("equivalent.py","pv_groups.py","test_equivalent.py","example.json","README.md")
    files = {n:(HERE/n).read_bytes() for n in names}
    files["gridwork_projection.py"] = projection.encode()
    files["LICENSE"] = (repo/"LICENSE").read_bytes()
    files["SHA256SUMS.txt"] = "".join(hashlib.sha256(v).hexdigest()+"  "+k+"\n" for k,v in sorted(files.items())).encode()
    with ZipFile(destination,"x") as archive:
        for name, body in sorted(files.items()):
            entry = ZipInfo(name,(2026,12,23,0,0,0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            entry.compress_type = ZIP_DEFLATED
            archive.writestr(entry, body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
