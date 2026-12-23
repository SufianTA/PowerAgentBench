"""Census of original MATPOWER 8.1 files. Only numerical receipts leave scratch."""
import argparse
from array import array
import base64
from collections import Counter, defaultdict
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
GRID = HERE.parents[2]
READER = GRID / "research/diagnostic_extension/arena_bridge"
sys.path[:0] = [str(READER), str(GRID)]
from literal import Unsupported, parse_source
from regulation_audit.check import inputs
from adapter_review.review import physics_method

MP = "1a828c7af590714499284e36ee9c81273388c594"
DATA_TREE = "319f3af3b64acec8b527bf9b2501d1c3f0123e39"
LOCK = {READER / "literal.py": "acb7f3b58eb9cf815ada4978ad6eac70cc0f5fba",
        GRID / "regulation_audit/check.py": "cc7ada35bea218a21ed507d71b581a848c47f7b3",
        GRID / "adapter_review/review.py": "f001fa0ad19f7310364339cb4e3a569ef1c18a10",
        GRID / "audit.py": "e64fb036231e4e946d8829c4d5619b446c431f7f"}
KEYS = ("baseMVA", "bus", "gen", "branch")
TOL = 1e-6


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def placeholder(case):
    n = len(case["bus"])
    return {"bus_ids": [b[0] for b in case["bus"]], "vm_pu": [1.] * n, "va_deg": [0.] * n,
            "generation_by_bus_mva": [(0., 0.)] * n,
            "branch_from_mva": [(0., 0.)] * len(case["branch"]),
            "branch_to_mva": [(0., 0.)] * len(case["branch"])}


def scan(mp, reader):
    if git(mp, "rev-parse", "HEAD") != MP or git(mp, "rev-parse", "HEAD:data") != DATA_TREE:
        raise ValueError("MATPOWER pin differs")
    records = []
    for entry in git(mp, "ls-tree", "HEAD:data").splitlines():
        info, name = entry.split("\t", 1)
        mode, kind, sha = info.split()
        if mode != "100644" or kind != "blob" or not name.endswith(".m"):
            continue
        raw = (mp / "data" / name).read_bytes()
        if blob(raw) != sha:
            raise ValueError(f"Upstream file content differs: {name}")
        row = {"name": name, "role": "model" if name.startswith("case") else "helper",
               "git_blob": sha, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
        records.append(row)
        try:
            case = reader(raw)
        except (UnicodeError, Unsupported) as exc:
            row["reader"] = "refused"
            row["reader_reason"] = str(exc) if isinstance(exc, Unsupported) else "Invalid UTF-8"
            frame = exc.__traceback__
            while frame:
                if frame.tb_frame.f_code is parse_source.__code__ and str(exc) == "Repeated or unsupported MATPOWER source field":
                    row["first_field"] = frame.tb_frame.f_locals["field"]
                frame = frame.tb_next
            continue
        row["reader"] = "parsed"
        row["size"] = {k: len(case[k]) for k in ("bus", "gen", "branch")}
        try:
            inputs(case, placeholder(case), TOL)
            row["source_gate"] = "eligible"
        except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
            row["source_gate"] = "refused"
            row["source_gate_reason"] = str(exc)
    if len(records) != 84 or sum(r["role"] == "model" for r in records) != 78:
        raise ValueError("Frozen catalog denominator changed")
    return records


def native_rows(tmp, name, key, shape):
    values = array("d")
    with (tmp / f"{name}.{key}").open("rb") as f:
        values.fromfile(f, shape[0] * shape[1])
        assert not f.read(1)
    if sys.byteorder != "little":
        values.byteswap()
    return (values[i:i+shape[1]] for i in range(0, len(values), shape[1]))


def compare(case, name, info, tmp):
    summary = {"version_equal": case["version"] == info["version"], "fields": {}}
    for k in KEYS:
        expected = [[case[k]]] if k == "baseMVA" else case[k]
        shape = info["sizes"][k]
        dimensions = len(expected) == shape[0] and all(len(r) == shape[1] for r in expected)
        field = {"shape_equal": dimensions}
        summary["fields"][k] = field
        if not dimensions:
            continue
        unequal = outside = 0
        largest = 0.
        for source_row, native_row in zip(expected, native_rows(tmp, name, k, shape), strict=True):
            for a, b in zip(source_row, native_row, strict=True):
                if not math.isfinite(b):
                    raise ValueError(f"Nonfinite native value after literal acceptance in {name}/{k}")
                delta = abs(a - b)
                largest = max(largest, delta)
                unequal += a != b
                outside += delta > 1e-12 * max(1., abs(b))
        field.update(values=shape[0]*shape[1], unequal=unequal, outside_tolerance=outside, max_absolute=largest)
    return summary


def native_grade(case, name, info, tmp):
    if "pf_error" in info or not info.get("pf_converged"):
        return {"converged": False, "reason": info.get("pf_error", "native PF did not converge")}
    sol = {k: list(native_rows(tmp, name, "sol." + k, info["pf_sizes"][k])) for k in KEYS[1:]}
    # MATPOWER returned external order. Preserve native generator and branch row pairing.
    if [b[0] for b in sol["bus"]] != [b[0] for b in case["bus"]]:
        raise ValueError("Native external bus order differs")
    if [g[0] for g in sol["gen"]] != [g[0] for g in case["gen"]]:
        raise ValueError("Native external generator order differs")
    if [(b[0], b[1]) for b in sol["branch"]] != [(b[0], b[1]) for b in case["branch"]]:
        raise ValueError("Native external branch order differs")
    totals = defaultdict(complex)
    for g in sol["gen"]:
        if g[7] > 0:
            totals[g[0]] += complex(g[1], g[2])
    state = {"converged": True, "bus_ids": [b[0] for b in sol["bus"]],
             "vm_pu": [b[7] for b in sol["bus"]], "va_deg": [b[8] for b in sol["bus"]],
             "generation_by_bus_mva": [(totals[b[0]].real, totals[b[0]].imag) for b in sol["bus"]],
             "branch_from_mva": [b[13:15] for b in sol["branch"]],
             "branch_to_mva": [b[15:17] for b in sol["branch"]]}
    grade = physics_method({"case": case, "profile": "basic", "solution": state}, TOL, True)
    return {"converged": True, "decision": grade["decision"], "reason": grade.get("reason"),
            "residuals": grade.get("max_residuals"), "pv_checked": grade.get("pv_checked")}


def census(mp, reader=parse_source, *, solve_all=False):
    for path, sha in LOCK.items():
        if blob(path.read_bytes()) != sha:
            raise ValueError(f"Released implementation changed: {path.name}")
    records = scan(mp, reader)
    models = [r for r in records if r["role"] == "model"]
    eligible = sorted((r for r in models if r.get("source_gate") == "eligible"),
                      key=lambda r: (r["size"]["bus"], r["name"]))
    selected = sorted({eligible[i]["name"] for i in (0, (len(eligible)-1)//2, -1)}) if eligible else []
    if solve_all:
        selected = sorted(r["name"] for r in eligible)
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        for filename, names in [("cases", [r["name"] for r in models]), ("selected", selected)]:
            (tmp / f"{filename}.txt").write_text("\n".join(Path(f).stem for f in names) + "\n")
        env = dict(os.environ, CATALOG_MATPOWER=str(mp), CATALOG_SCRATCH=directory)
        subprocess.run(["octave-cli", "--quiet", "--no-init-file", "--path", str(HERE),
                        "--eval", "native()"], env=env, check=True)
        for row in models:
            name = Path(row["name"]).stem
            info = json.loads((tmp / f"{name}.json").read_text())
            row["native_loaded"] = info["loaded"]
            if not info["loaded"]:
                row["native_reason"] = info["load_error"].replace(str(mp), "<MATPOWER>")
                continue
            row["native_sizes"] = info["sizes"]
            row["native_fields"] = info["fields"]
            if row["reader"] == "parsed":
                case = reader((mp / "data" / row["name"]).read_bytes())
                row["native_comparison"] = compare(case, name, info, tmp)
                if row["name"] in selected:
                    row["native_pf_basic"] = native_grade(case, name, info, tmp)
    count = lambda key: dict(sorted(Counter(r[key] for r in models if key in r).items()))
    return {"schema": "matpower-stock-source-catalog/v1", "matpower_commit": MP, "data_tree": DATA_TREE,
            "implementation_blobs": {str(p.relative_to(GRID)).replace(os.sep, "/"): h for p, h in LOCK.items()},
            "octave": info["octave"], "model_count": len(models), "helper_count": len(records)-len(models),
            "model_reader": count("reader"), "model_first_refusal": count("reader_reason"),
            "model_source_gate": count("source_gate"), "native_loaded": sum(r["native_loaded"] for r in models),
            "selected_native_pf_basic": selected, "records": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matpower", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = census(args.matpower.resolve())
    raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    args.output.write_bytes(raw)
    print(json.dumps({k:v for k,v in result.items() if k != "records"}, indent=2))
    print("CATALOG_RECEIPT_GZIP=" + base64.b64encode(gzip.compress(raw, mtime=0)).decode())


if __name__ == "__main__":
    main()
