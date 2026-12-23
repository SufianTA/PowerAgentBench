"""Decompose two converged runs in one source-bound PowerArena custom export."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZipFile

from decompose import SCHEMA, Unavailable, decompose, write_new, add_precision_options

BRIDGE = Path(__file__).resolve().parents[2] / "diagnostic_extension" / "arena_bridge"
CATALOG = Path(__file__).resolve().parents[1] / "catalog"
sys.path.insert(0,str(CATALOG))
# This bridge instance is part of the checksum-pinned qualified reader in the kit.
from qualified_reader import VERSION as READER_VERSION, _bridge as bridge


def compare(archive, source, left, right, rows=False, left_resolution=None, right_resolution=None):
    require=bridge.require
    require(left != right, "Two distinct solver names are required")
    raw=source.read_bytes()
    with archive.open("rb") as stream:
        h=hashlib.sha256()
        while block := stream.read(1024*1024):
            h.update(block)
        stream.seek(0)
        with ZipFile(stream) as z:
            require(len(z.namelist())==len(set(z.namelist())), "Duplicate archive member")
            manifest=bridge.json_member(z,"manifest.json")
            report=bridge.json_member(z,"report.json")
            case,desc,profile=bridge.bind(report,manifest,raw)
            states,decisions=[],{}
            for name in (left,right):
                require(name in manifest["solvers"], "Requested solver absent from archive")
                meta=manifest["solvers"][name]
                run=next(r for r in report["runs"] if r["solver"]==name)
                # Verify original manifest, summary, run and CSV bindings on this same open archive.
                review=bridge.inspect_solver(z,name,meta,run,case,desc,profile,1e-6)
                decisions[name]=review["decision"]
                states.append(bridge.source_state(z,name,case))
            result=decompose(case,*states,rows=rows,left_resolution=left_resolution,right_resolution=right_resolution)
    result.update(left=left,right=right,full_source_review=decisions,profile=profile,
                  source_sha256=hashlib.sha256(raw).hexdigest(),archive_sha256=h.hexdigest(),
                  source_reader_version=READER_VERSION,
                  alignment="PowerIO 0.12.5 original directed branch UIDs, bound to upload")
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("source",type=Path)
    parser.add_argument("left")
    parser.add_argument("right")
    parser.add_argument("--rows",action="store_true")
    parser.add_argument("--output",type=Path)
    add_precision_options(parser)
    args=parser.parse_args()
    try:
        result=compare(args.archive,args.source,args.left,args.right,args.rows,args.left_resolution,args.right_resolution)
    except (OSError,ArithmeticError,Unavailable)+bridge.FORMAT_ERRORS as exc:
        reason = str(exc) if isinstance(exc,Unavailable) else bridge.problem(exc)
        result={"schema":SCHEMA,"status":"unavailable","reason":reason}
    payload=json.dumps(result,indent=2,allow_nan=False)+"\n"
    if args.output:
        try:
            write_new(args.output, payload)
        except OSError as exc:
            parser.exit(2,f"cannot write report: {exc}\n")
    else:
        print(payload,end="")
    return 0 if result["status"]=="compared" else 2


if __name__=="__main__":
    raise SystemExit(main())
