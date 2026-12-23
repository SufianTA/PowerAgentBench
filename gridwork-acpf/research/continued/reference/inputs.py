"""Materialize eight synthetic MATPOWER cases with reproducible bytes."""
import hashlib
import json
import sys
from pathlib import Path


LOADS = (0, 30, -40, -80)
ORDERS = ("AB", "BA")


def case_name(load, order):
    label = f"minus{abs(load)}" if load < 0 else str(load)
    return f"q{label}_{order.lower()}"


def case_bytes(load, order):
    name = case_name(load, order)
    gens = {"A": "2 15 0 5 -5 1.04 100 1 100 0", "B": "2 25 0 40 -40 1.04 100 1 100 0"}
    generator_rows = ["1 0 0 500 -500 1 100 1 500 -500"] + [gens[unit] for unit in order]
    rows = "\n".join(row + " 0 0 0 0 0 0 0 0 0 0 0;" for row in generator_rows)
    return f"""function mpc = {name}
mpc.version = '2';
mpc.baseMVA = 100;
mpc.bus = [
1 3 60 15 0 0 1 1 0 110 1 1.1 0.9;
2 2 0 {load} 0 0 1 1 0 110 1 1.1 0.9;
];
mpc.gen = [
{rows}
];
mpc.branch = [
1 2 0 0.25 0 0 0 0 0 0 1 -360 360;
];
end
""".encode("ascii")


def prepare(folder):
    folder.mkdir(parents=True, exist_ok=True)
    manifest = []
    for load in LOADS:
        for order in ORDERS:
            name = case_name(load, order)
            data = case_bytes(load, order)
            (folder / (name + ".m")).write_bytes(data)
            manifest.append({"name": name, "q_demand_mvar": load, "order": order,
                             "source_sha256": hashlib.sha256(data).hexdigest()})
    (folder / "manifest.json").write_bytes(json.dumps(manifest, indent=2).encode("ascii"))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
