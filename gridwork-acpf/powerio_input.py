"""Convert a balanced PowerIO 0.12.5 network into solver input and a provenance sidecar."""
import argparse
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import re
import sys


def to_arrays(text):
    # PowerIO emits literal numeric matrices. No MATLAB code is executed.
    text = re.sub(r"%[^\n]*", "", text)
    case = {"version": "2", "baseMVA": float(re.search(r"mpc\.baseMVA\s*=\s*([.\dEe+-]+)", text)[1])}
    fields = ["bus", "gen", "branch"]
    if re.search(r"\bmpc\.dcline\s*=", text):
        fields.append("dcline")
    for field in fields:
        literal = re.search(rf"\bmpc\.{field}\s*=\s*\[(.*?)\]", text, re.S)
        if literal is None:
            raise ValueError(f"Expected an emitted literal MATPOWER {field} matrix")
        matrix = literal[1]
        rows = [[float(n) for n in row.replace(",", " ").split()] for row in matrix.split(";") if row.strip()]
        # Strict JSON represents unbounded input columns as numeric strings.
        case[field] = [[x if math.isfinite(x) else str(x) for x in row] for row in rows]
    return case


def verify_source_dclines(source, case):
    """Refuse an explicit nonempty native declaration lost in PowerIO's round-trip."""
    if case.get("dcline"):
        return
    plain = re.sub(rb"%[^\r\n]*", b"", source)
    for declaration in re.finditer(rb"\bmpc\.dcline\s*=\s*", plain):
        rhs = plain[declaration.end():]
        if not re.match(rb"\[\s*\][ \t]*(?:;|\r?\n|$)", rhs):
            raise ValueError("Source declares MATPOWER dcline but PowerIO emitted no converter rows")


def convert(path, is_ir=False):
    import powerio

    if importlib.metadata.version("powerio") != "0.12.5":
        raise ValueError("This bridge targets PowerIO 0.12.5")
    source = path.read_bytes()
    module = powerio.deserialize(source) if is_ir else powerio.parse(str(path))
    if not isinstance(module.value, powerio.BalancedNetwork):
        raise ValueError("Expected a balanced network module")
    # Emit normalized literal matrices, even when the input .m file has executable expressions.
    snapshot = powerio.serialize(module)
    restored = powerio.deserialize(snapshot.artifacts[0].data)
    out = powerio.emit(restored, "matpower")
    case = to_arrays(out.text)
    if not is_ir and path.suffix.lower() == ".m":
        verify_source_dclines(source, case)
    diagnostics = []
    for stage, notes in (("input", module.diagnostics), ("serialize", snapshot.diagnostics),
                         ("restore", restored.diagnostics), ("emit", out.diagnostics)):
        for d in powerio.diagnostic_records(notes):
            diagnostics.append({"stage": stage, **d})
    return case, {"source_sha256": hashlib.sha256(source).hexdigest(),
                                 "powerio": "0.12.5", "id_map": out.id_map, "diagnostics": diagnostics}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("--ir", action="store_true", help="Read serialized PowerIO IR")
    ap.add_argument("--receipt", type=Path, required=True)
    ap.add_argument("--accept-warnings", action="store_true", help="Proceed after reviewing conversion warnings")
    args = ap.parse_args()
    case, receipt = convert(args.source, args.ir)
    args.receipt.write_text(json.dumps(receipt, indent=2, default=str))
    levels = {str(d.get("severity", "")).lower() for d in receipt["diagnostics"]}
    if any("error" in s or "fatal" in s for s in levels):
        sys.exit("Conversion error; see receipt")
    if not args.accept_warnings and any("warn" in s for s in levels):
        sys.exit("Review conversion warnings in receipt")
    print(json.dumps(case, allow_nan=False))
