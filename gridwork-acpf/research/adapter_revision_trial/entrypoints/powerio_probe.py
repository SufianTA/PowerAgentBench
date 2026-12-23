"""Check what the pinned PowerIO MATPOWER bridge retains, with numeric AC controls."""
import argparse
import json
from pathlib import Path
import tempfile
import sys

import powerio
ROOT = Path(__file__).resolve().parents[3]


def inspect_source(path, source, field):
    from powerio_input import convert
    from solver import solve
    text = "function mpc = manufactured\nmpc.version = '2';\nmpc.baseMVA = 100;\n"
    for key in ("bus", "gen", "branch"):
        rows = [" ".join(map(str, row)) for row in source[key]]
        text += f"mpc.{key} = [\n" + ";\n".join(rows) + ";\n];\n"
    path.write_text(text + field + "\n", encoding="utf-8")
    raw = powerio.parse(str(path))
    encoded = powerio.serialize(raw)
    restored = powerio.deserialize(encoded.artifacts[0].data)
    emitted = powerio.emit(restored, "matpower")
    # Use the current research reader to inspect raw PowerIO output even when the
    # historical product bridge silently drops the extension.
    import importlib.util
    spec = importlib.util.spec_from_file_location("trial_current_bridge", ROOT / "powerio_input.py")
    current = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(current)
    parsed = current.to_arrays(emitted.text)
    row = {"upstream_emitted_dcline": parsed.get("dcline"), "diagnostics": []}
    for name, stage in [("parse", raw), ("serialize", encoded), ("restore", restored), ("emit", emitted)]:
        row["diagnostics"] += [{"stage": name, **entry} for entry in powerio.diagnostic_records(stage.diagnostics)]
    try:
        case, _ = convert(path)
        answer = solve(case)
        row.update(adapter_refused=False, solver_converged=answer["converged"], solver_status=answer["status"])
    except ValueError as err:
        row.update(adapter_refused=True, reason=str(err))
    return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--product", type=Path, default=ROOT)
    parser.add_argument("--observe", action="store_true")
    args = parser.parse_args()
    product = args.product.resolve()
    sys.path.insert(0, str(product))
    source = json.loads((product / "two_bus.json").read_text())
    dc = "mpc.dcline = [1 2 {} 5 5 0 0 1 1 0 10 -10 10 -10 10 0 0;];"
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, row in [("absent", ""), ("empty", "mpc.dcline = [];"),
                          ("offline", dc.format(0)), ("active", dc.format(1))]:
            results[name] = inspect_source(Path(tmp) / "manufactured.m", source, row)
    print("POWERIO_ENTRYPOINTS", json.dumps(results, sort_keys=True, default=str))
    if args.observe:
        raise SystemExit(0)
    assert all(results[k].get("solver_converged") for k in ("absent", "empty"))
    assert results["active"]["adapter_refused"] or results["active"]["solver_status"] == "invalid_case"
    if results["offline"]["upstream_emitted_dcline"]:
        assert results["offline"].get("solver_converged")
    else:
        assert results["offline"]["adapter_refused"]
