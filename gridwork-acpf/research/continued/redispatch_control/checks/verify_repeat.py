"""Recheck the two independent upstream solver executions against the published receipt."""

import gzip
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from verify import summarize


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    receipt = json.loads((ROOT / "repeat.json").read_bytes())
    endpoints = json.loads((ROOT / "endpoints.json").read_bytes())
    cases_digest = digest((ROOT / "PowerGrid_RTS73_Redispatch_Cases.zip").read_bytes())
    verified = []
    for prefix, filename in (("first", "evidence.json.gz"), ("repeat", "repeat-evidence.json.gz")):
        raw = (ROOT / filename).read_bytes()
        assert digest(raw) == receipt[prefix + "_compressed_evidence_sha256"]
        assert cases_digest == receipt[prefix + "_zip_sha256"]
        state = json.loads(gzip.decompress(raw))
        assert summarize(state) == endpoints
        assert state.pop("runner") == receipt[prefix + "_revision"]
        assert state.pop("run_id") == receipt[prefix + "_run"]
        canonical = json.dumps(state, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        assert digest(canonical) == receipt[prefix + "_content_excluding_run_id_and_runner_sha256"]
        verified.append(state)
    assert verified[0] == verified[1]
    print("Both native executions reproduced identical OPF, PF and case content.")


if __name__ == "__main__":
    main()
