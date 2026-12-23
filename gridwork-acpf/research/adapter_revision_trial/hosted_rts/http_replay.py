"""Replay the private hosted RTS-24 tables against the PowerGrid HTTP service."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZipFile

EXPECTED_UPLOAD = "a383a9001fd03ab54b2bc590364a71119fd07e82ab814adfd824ce08f9eb26ce"

def table(archive, engine, name):
    key = name
    rows = list(csv.DictReader(io.StringIO(archive.read(f"{engine}/{name}.csv").decode())))
    by_id = {r[key]:r for r in rows}
    if len(rows) != len(by_id):
        raise ValueError(f"Duplicate {engine} {name} identifier")
    return by_id

def main(archive_path, native_receipts, product):
    sys.path.insert(0, str(product.resolve()))
    from arena.identity import branch_ids, generator_ids
    from system.test_server import running_server
    with ZipFile(native_receipts) as archive:
        case = json.loads(archive.read("3.5.6.json"))["cases"]["case24_ieee_rts"]
    case_bytes = json.dumps(case,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    if hashlib.sha256(case_bytes).hexdigest() != "54240353e30ea27261103fdb355900cc663bb2531e8c273ec58c8cb930947333":
        raise ValueError("Native case fields differ from the registered comparison")
    output = {}
    with ZipFile(archive_path) as archive, TemporaryDirectory() as tmp, running_server(Path(tmp)/"audit.db") as port:
        manifest = json.loads(archive.read("manifest.json"))
        report = json.loads(archive.read("report.json"))
        if manifest["profile"] != "pf-basic-v1" or report["upload"]["sha256"] != EXPECTED_UPLOAD:
            raise ValueError("Expected the verified official RTS-24 upload under the basic profile")
        if len(report["cases"]) != 1 or any(report["cases"][0]["bus_kinds_restated"].values()):
            raise ValueError("Unexpected cases or restated bus types")
        for engine in ("matpower","pandapower"):
            verified = json.loads(archive.read(engine+"/verification.json"))
            if verified["termination"] != "converged" or verified["status"] != "verified":
                raise ValueError("Expected the verified and converged published solver result")
            bus = table(archive,engine,"bus")
            gen = table(archive,engine,"gen")
            branch = table(archive,engine,"branch")
            ids = [int(b[0]) for b in case["bus"]]
            gids = generator_ids(case)
            bids = branch_ids("case24_ieee_rts",case["branch"])
            if set(bus) != set(map(str,ids)) or set(gen) != set(gids.values()) or set(branch) != set(bids.values()):
                raise ValueError("Incomplete or ambiguous hosted row identities")
            totals = {n:[0.0,0.0] for n in ids}
            for i, name in gids.items():
                g = case["gen"][i]
                pair = [float(gen[name][k]) for k in ("p_mw","q_mvar")]
                if g[7] <= 0 and any(x != 0 for x in pair):
                    raise ValueError("Nonzero offline-unit output")
                if g[7] > 0:
                    for j,p in enumerate(pair):
                        totals[int(g[0])][j] += p
            solution = {"converged":True, "bus_ids":ids, "vm_pu":[float(bus[str(n)]["vm_pu"]) for n in ids],
                        "va_deg":[float(bus[str(n)]["va_deg"]) for n in ids],
                        "generation_by_bus_mva":[totals[n] for n in ids]}
            for side in ("from","to"):
                solution["branch_"+side+"_mva"] = [[float(branch[bids[i]]["p_"+side+"_mw"]),
                     float(branch[bids[i]]["q_"+side+"_mvar"])] for i in range(len(bids))]
            body = json.dumps({"case":case,"solution":solution,"profile":"basic"}, allow_nan=False).encode()
            req = Request(f"http://127.0.0.1:{port}/api/regulation-audit",body,{"Content-Type":"application/json"})
            try:
                response = urlopen(req,timeout=30)
            except HTTPError as exc:
                response = exc
            with response as resp:
                audit = json.load(resp)
                status = resp.status
            receipt = hashlib.sha256(body).hexdigest()
            if audit.get("request_sha256") != receipt:
                raise ValueError("HTTP receipt does not match the submitted candidate")
            output[engine] = {"http":status,"decision":audit["decision"],"request_sha256":receipt,
                              "pv_checked":audit.get("pv_checked"),"failing_checks":audit.get("failing_checks"),
                              "max_residuals":audit.get("max_residuals")}
    return output

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("native_receipts",type=Path)
    p.add_argument("product",type=Path)
    args = p.parse_args()
    print(json.dumps(main(args.archive,args.native_receipts,args.product),indent=2,allow_nan=False))
