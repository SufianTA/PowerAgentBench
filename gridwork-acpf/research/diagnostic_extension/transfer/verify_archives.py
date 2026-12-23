"""Recompute native differences, input mutations and HTTP request digests from the raw ZIPs."""
from argparse import ArgumentParser
from copy import deepcopy
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
from zipfile import ZipFile


def canonical_digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return sha256(raw).hexdigest()


def check_pair(case, states, pair):
    vertices = [dict(zip(s["bus_ids"], s["vm_pu"], strict=True)) for s in states]
    vm = max(abs(vertices[0][int(b[0])] - vertices[1][int(b[0])]) for b in case["bus"] if b[1] != 4)
    gaps = []
    for end in ("from", "to"):
        key = f"branch_{end}_mva"
        for left, right in zip(states[0][key], states[1][key], strict=True):
            gaps.extend(abs(a-b)/case["baseMVA"] for a, b in zip(left, right, strict=True))
    if not isclose(vm, pair["max_vm_pu"], rel_tol=1e-12, abs_tol=1e-15):
        raise ValueError("Raw voltages disagree with the released peak difference")
    if not isclose(max(gaps), pair["max_terminal_component_pu"], rel_tol=1e-12, abs_tol=1e-15):
        raise ValueError("Raw terminal components disagree with the released peak difference")


def validate(ledger, directory):
    count = 0
    for stratum in ledger["strata"]:
        name = stratum["metadata"]["case"]
        percent = stratum["metadata"]["load_percent"]
        with ZipFile(directory / f"states-{name}-{percent}.zip") as archive:
            if json.loads(archive.read("stratum.json")) != stratum:
                raise ValueError("Archive and permanent stratum differ")
            with ZipFile(directory / f"states-{name}-100.zip") as nominal:
                baseline = json.loads(nominal.read("basic/input.json"))
            for pair in stratum["pairs"]:
                t = pair["treatment"]
                case = json.loads(archive.read(t+"/input.json"))
                expected = deepcopy(baseline)
                refs = {int(b[0]) for b in expected["bus"] if b[1] == 3}
                for bus in expected["bus"]:
                    bus[2] *= percent/100
                    bus[3] *= percent/100
                if t == "widened_qlim":
                    for gen in expected["gen"]:
                        if gen[7] > 0 and int(gen[0]) in refs:
                            gen[3], gen[4] = 1e7, -1e7
                if expected != case:
                    raise ValueError("Input changed outside the registered interventions")
                states = []
                for name_engine in ("matpower","powergrid"):
                    row = next(r for r in stratum["cells"] if r["engine"]==name_engine and r["treatment"]==t)
                    if row["source_case_sha256"] != canonical_digest(case):
                        raise ValueError("Source matrix SHA-256 does not match the actual input")
                    if row["status"] != "converged":
                        continue
                    prefix = t+"/"+name_engine
                    state = json.loads(archive.read(prefix+".state.json"))
                    states.append(state)
                    if canonical_digest(state) != row["state_sha256"]:
                        raise ValueError("Native state SHA-256 does not match")
                    frozen = {"profile":row["profile"], "case":case, "solution":state}
                    receipt = json.loads(archive.read(prefix+".http.json"))
                    if receipt["decision"] != row["decision"] or canonical_digest(frozen) != receipt["request_sha256"] or receipt["request_sha256"] != row["http_request_sha256"]:
                        raise ValueError("HTTP receipt differs from the reconstructed request or decision")
                    if name_engine == "matpower":
                        trace = archive.read(prefix+".native.json.trace.txt")
                        if row["native_transcript_sha256"] != sha256(trace).hexdigest():
                            raise ValueError("Native Octave transcript SHA-256 does not match")
                    count += 1
                if len(states)==2:
                    check_pair(case, states, pair)
    return count


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("ledger", type=Path)
    p.add_argument("archive_dir", type=Path)
    args=p.parse_args()
    print(f"Verified {validate(json.loads(args.ledger.read_bytes()), args.archive_dir)} native states against raw matrices, HTTP requests and receipts.")
