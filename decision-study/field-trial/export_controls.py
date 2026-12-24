import json
from pathlib import Path
import sys
from oracle import solve


if __name__ == "__main__":
    controls, field, dest = map(Path, sys.argv[1:])
    inputs = json.loads(field.read_text())
    for row in json.loads((controls/"public.json").read_text())["cases"]:
        inputs.append({"id": row["id"], "network_input": row["input"],
                       "reference": {"status": "ok", **solve(row["input"])}})
    if len(inputs) != 78:
        raise ValueError("Expected 72 source-rating observations and 6 directional controls")
    dest.write_text(json.dumps(inputs,allow_nan=False))
