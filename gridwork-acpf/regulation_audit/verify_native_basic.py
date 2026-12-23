"""Send the result of the native MATPOWER basic solve to the real PowerGrid service."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from check import ROOT
from system.test_server import running_server

raw = Path("native-basic.json").read_bytes()
request = json.loads(raw)
case = request["case"]
gens = case["gen"]
counts = {"qmin_unbounded": sum(g[4] == "-inf" for g in gens),
          "qmax_unbounded": sum(g[3] == "+inf" for g in gens)}
if request["profile"] != "basic" or not any(counts.values()):
    raise ValueError("Expected native unlimited generator capability with the basic control profile")
with TemporaryDirectory() as tmp, running_server(Path(tmp)/"study.sqlite") as port:
    req = Request(f"http://127.0.0.1:{port}/api/regulation-audit", data=raw,
                  headers={"Content-Type": "application/json"})
    try:
        response = urlopen(req, timeout=30)
    except HTTPError as exc:
        response = exc
    with response:
        report = json.load(response)
        status = response.status
source = Path("matpower-source/data/case1354pegase.m")
receipt = {"case": "case1354pegase", "profile": "basic", "http_status": status,
           "matpower_commit": "e6191418d34535cd5001ad8ea8c6cdb76d157926",
           "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
           "buses": len(case["bus"]), "generators": len(gens), "branches": len(case["branch"]),
           **counts, "report": report}
print("NATIVE_BASIC_RECEIPT " + json.dumps(receipt, allow_nan=False))
Path("native-basic-receipt.json").write_text(json.dumps(receipt, indent=2, allow_nan=False))
if status != 200 or report["decision"] != "accepted" or report["request_sha256"] != hashlib.sha256(raw).hexdigest():
    raise RuntimeError("The native basic candidate was not admitted; see the recorded receipt")
