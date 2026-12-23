"""Source-model review of AC solver exports. Requires only Python 3.10+."""
import argparse
from functools import partial
import hashlib
import json
import math
from pathlib import Path
import platform
import shutil
import statistics
import sys
import tempfile
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from regulation_audit.check import audit_state, bus_id, finite

VERSION = "1.1.0"
DEFAULT_TOL = 1e-6
METHODS = ("convergence", "voltage", "physics_without_terminals", "physics")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def verdict(decision, reason=None, witness=None):
    return {"decision": decision, "reason": reason, "location": witness["location"] if witness else None,
            "witness": witness}


def native_flag(row):
    candidate = row.get("solution")
    if isinstance(candidate, dict) and candidate.get("converged") is True:
        return verdict("accepted")
    return verdict("indeterminate", "A converged candidate is required")


def voltages(state, active):
    if state.get("converged") is not True:
        raise ValueError("A converged state is required for the voltage comparison")
    ids = [bus_id(n) for n in state["bus_ids"]]
    if len(ids) != len(set(ids)) or len(ids) != len(state["vm_pu"]):
        raise ValueError("Ambiguous bus identifiers or magnitude row count")
    values = {n: finite(v) for n, v in zip(ids, state["vm_pu"]) if n in active}
    if set(values) != active or not all(x > 0 for x in values.values()):
        raise ValueError("Missing or invalid energized-bus voltage")
    return values


def voltage_method(row, tol):
    try:
        active = {bus_id(b[0]) for b in row["case"]["bus"] if b[1] != 4}
        if not active:
            return verdict("indeterminate", "No energized bus voltage to compare")
        ref = voltages(row["reference"], active)
        sol = voltages(row["solution"], active)
        n = max(sorted(active), key=lambda i: abs(ref[i] - sol[i]))
        gap = abs(ref[n] - sol[n])
        if gap > tol:
            return verdict("inconsistent", "Candidate and reference voltage magnitudes differ",
                           {"location": f"bus:{n}", "quantity": "reference_voltage_magnitude",
                            "unit": "pu", "expected": ref[n], "observed": sol[n],
                            "absolute_residual": gap, "threshold": tol,
                            "normalized_residual": gap})
        return verdict("accepted")
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, ArithmeticError) as exc:
        return verdict("indeterminate", str(exc))


def physics_method(row, tol, terminals):
    worst = None
    by_check = {}

    def observe(location, quantity, unit, expected, observed, scale):
        nonlocal worst
        distance = abs(expected - observed) / scale
        if distance <= tol:
            return
        group = quantity.split("_")[0]
        if group == "unowned":
            group = "reported"
        if group in by_check and distance <= by_check[group]["normalized_residual"]:
            return
        item = {"location": location, "quantity": quantity, "unit": unit,
                "expected": expected, "observed": observed, "absolute_residual": abs(expected-observed),
                "threshold": tol*scale, "normalized_residual": distance}
        if location.startswith("branch:"):
            i = int(location.split(":")[1]) - 1
            branch = row["case"]["branch"][i]
            item["source_buses"] = [bus_id(branch[0]), bus_id(branch[1])]
        by_check[group] = item
        if worst is None or distance > worst["normalized_residual"]:
            worst = item

    profile = row.get("profile")
    report = audit_state(row.get("case"), row.get("solution"), profile, tol,
                         check_terminal_reports=terminals, observe=observe)
    if report["decision"] == "indeterminate":
        return verdict("indeterminate", report.get("reason"))
    for witness in report["witnesses"]:
        loc = "bus:" + str(witness["bus"])
        vm, target = witness["vm_pu"], witness["target_pu"]
        q = witness["q_reconstructed_mvar"]
        mode = witness["nearest_admissible_mode"]
        if mode == "target":
            vstar = target
            qstar = q if profile == "basic" else min(max(q, float(witness["qmin_mvar"])),
                                                      float(witness["qmax_mvar"]))
        elif mode == "at_qmin":
            vstar, qstar = max(vm, target), float(witness["qmin_mvar"])
        else:
            vstar, qstar = min(vm, target), float(witness["qmax_mvar"])
        observe(loc, "regulator_voltage:" + mode, "pu", vstar, vm, 1.0)
        observe(loc, "regulator_Q:" + mode, "MVAr", qstar, q, report["base_mva"])
    decision = report["decision"]
    output = verdict(decision, ", ".join(report["failing_checks"]) or None,
                     worst if decision == "inconsistent" else None)
    output.update(failing_checks=report["failing_checks"], max_residuals=report["max_residuals"],
                  pv_checked=report["pv_checked"])
    output["worst_by_check"] = by_check
    return output


def methods(tol):
    return {"convergence": native_flag, "voltage": partial(voltage_method, tol=tol),
            "physics_without_terminals": partial(physics_method, tol=tol, terminals=False),
            "physics": partial(physics_method, tol=tol, terminals=True)}


def read_state(raw, path, case_bytes, profile):
    doc = json.loads(raw)
    if not isinstance(doc, dict):
        raise ValueError(f"{path.name} must be a JSON object")
    digest = doc.get("input_sha256")
    if digest is not None and digest != sha(case_bytes):
        raise ValueError(f"{path.name} case digest differs from supplied bytes")
    if doc.get("profile", profile) != profile:
        raise ValueError(f"{path.name} declares a different profile")
    return doc.get("solution", doc)


def observation(case_path, state_path, profile, ref_path, tol):
    case_bytes = case_path.read_bytes()
    state_bytes = state_path.read_bytes()
    files = {"case": case_bytes, "solution": state_bytes}
    if ref_path:
        files["reference"] = ref_path.read_bytes()
    row = {"case": {}, "solution": {}, "profile": profile}
    try:
        row["case"] = json.loads(case_bytes)
        if not isinstance(row["case"], dict):
            raise ValueError("Source case must be a JSON object")
        row["solution"] = read_state(state_bytes, state_path, case_bytes, profile)
        assessments = {name: fn(row) for name, fn in methods(tol).items() if name != "voltage"}
    except (TypeError, ValueError) as exc:
        row["case"] = row["case"] if isinstance(row["case"], dict) else {}
        assessments = {name: verdict("indeterminate", str(exc)) for name in METHODS if name != "voltage"}
    if ref_path:
        try:
            row["reference"] = read_state(files["reference"], ref_path, case_bytes, profile)
            assessments["voltage"] = voltage_method(row, tol)
        except (TypeError, ValueError) as exc:
            assessments["voltage"] = verdict("indeterminate", str(exc))
    return row, {"profile": profile, "case_sha256": sha(case_bytes), "state_sha256": sha(state_bytes),
                 "reference_sha256": sha(files["reference"]) if ref_path else None,
                 "methods": assessments, "decision": assessments["physics"]["decision"]}, files


def changed_fields(first, second):
    return sorted(k for k in first.keys() | second.keys() if first.get(k) != second.get(k)
                  or (k in first) != (k in second))


def run_diff(args):
    old, a, old_files = observation(args.old_case, args.old_solution, args.old_profile, None, args.tolerance)
    new, b, new_files = observation(args.new_case, args.new_solution, args.new_profile, None, args.tolerance)
    case_changes = changed_fields(old["case"], new["case"])
    comparison = voltage_method({**new, "reference": old["solution"]}, args.tolerance)
    changes = []
    if case_changes:
        changes.append("Source field values or row order changed; electrical equivalence requires independent evidence")
    if args.old_profile != args.new_profile:
        changes.append("Different declared control profiles")
    if not case_changes and args.old_profile == args.new_profile and a["decision"] == b["decision"] == "accepted":
        changes.append("Both states meet the same checked source and control constraints")
    if "inconsistent" in (a["decision"], b["decision"]):
        changes.append("A reported state violates a checked constraint; inspect its physical witness")
    if "indeterminate" in (a["decision"], b["decision"]):
        changes.append("Available evidence cannot grade at least one state")
    files = {label+"_"+name: raw for label, members in (("old",old_files),("new",new_files))
             for name,raw in members.items()}
    return {"old": a, "new": b, "source_fields_changed": case_changes,
            "magnitude_comparison": comparison, "interpretation": changes, "decision": b["decision"],
            "old_revision": args.old_revision, "new_revision": args.new_revision}, files


def preserve(destination, files, report):
    """Publish complete original inputs and their ledger together, without replacing an old bundle."""
    if destination.exists():
        raise ValueError(f"Choose a fresh evidence directory: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".adapter-review-", dir=destination.parent))
    try:
        ledger = {}
        for name, raw in files.items():
            (stage/(name+".json")).write_bytes(raw)
            ledger[name+".json"] = sha(raw)
        (stage/"input-digests.json").write_text(json.dumps(ledger, indent=2) + "\n")
        (stage/"review.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
        stage.rename(destination)
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def trial(path, tolerance, repeats):
    raw = path.read_bytes()
    rows = json.loads(raw)
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty list of challenge inputs")
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Challenge IDs must be unique")
    predictions = []
    funcs = methods(tolerance)
    for index, row in enumerate(rows):
        result = {"id": row["id"], "input_sha256": sha(encode(row)), "methods": {}}
        # Rotate the starting method to reduce systematic cache/order effects.
        names = list(funcs)
        names = names[index%len(names):] + names[:index%len(names)]
        for name in names:
            elapsed = []
            for _ in range(repeats):
                start = perf_counter_ns()
                answer = funcs[name](row)
                elapsed.append(perf_counter_ns() - start)
            result["methods"][name] = {**answer, "elapsed_ns": elapsed[0],
                                       "median_ns": statistics.median(elapsed)}
        predictions.append(result)
    return {"schema": "adapter-review-trial/v1", "product_version": VERSION, "python": platform.python_version(),
            "platform": platform.platform(), "tolerance": tolerance, "repeats": repeats,
            "batch_sha256": sha(raw), "rows": predictions}


def explain_file(args):
    from restoration import explain
    row, report, files = observation(args.case, args.solution, args.profile, None, args.tolerance)
    digest = sha(encode(row["case"]))
    supplied = args.reference_case_sha256
    if args.reference is not None:
        try:
            files["reference"] = args.reference.read_bytes()
            ref_doc = json.loads(files["reference"])
            row["reference"] = read_state(files["reference"], args.reference, files["case"], args.profile)
            # A matched byte hash in a reference envelope also binds its source.
            if supplied is None and ref_doc.get("input_sha256") == sha(files["case"]):
                supplied = digest
        except (TypeError, ValueError, OSError, AttributeError) as exc:
            row["reference_error"] = str(exc)
    row["reference_case_sha256"] = supplied
    assessor = partial(physics_method, tol=args.tolerance, terminals=True)
    answer = explain(row,args.tolerance,args.max_fields,assessor,digest,report["methods"]["physics"])
    answer.update(product_version=VERSION,source_bytes_sha256=report["case_sha256"],
                  candidate_bytes_sha256=report["state_sha256"],
                  reference_bytes_sha256=sha(files["reference"]) if "reference" in files else None)
    if args.bundle:
        preserve(args.bundle,files,answer)
    return answer


def explain_trial(path,tolerance,limit):
    from restoration import explain
    raw = path.read_bytes()
    rows = json.loads(raw)
    if not isinstance(rows,list) or not rows:
        raise ValueError("Expected a nonempty list of challenge inputs")
    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate challenge identifiers")
    results = []
    assessor = partial(physics_method,tol=tolerance,terminals=True)
    for row in rows:
        start = perf_counter_ns()
        answer = explain(row,tolerance,limit,assessor,sha(encode(row["case"])))
        answer.update(id=row["id"],elapsed_ns=perf_counter_ns()-start,input_sha256=sha(encode(row)))
        results.append(answer)
    return {"schema":"adapter-explanation-trial/v1","product_version":VERSION,
            "input_sha256":sha(raw),"python":platform.python_version(),"rows":results}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version=VERSION)
    sub = p.add_subparsers(dest="action", required=True)
    one = sub.add_parser("one", help="Grade one solver state against its declared source")
    one.add_argument("case", type=Path)
    one.add_argument("solution", type=Path)
    one.add_argument("--reference", type=Path)
    one.add_argument("--profile", choices=("basic","qlim"), required=True)
    diff = sub.add_parser("diff", help="Grade two revisions separately, then compare")
    pair = sub.add_parser("pair", help="Compare two revisions using one source and one profile")
    pair.add_argument("case", type=Path)
    pair.add_argument("old_solution", type=Path)
    pair.add_argument("new_solution", type=Path)
    pair.add_argument("--profile", choices=("basic","qlim"), required=True)
    for prefix in ("old", "new"):
        diff.add_argument(prefix + "_case", type=Path)
        diff.add_argument(prefix + "_solution", type=Path)
        diff.add_argument("--" + prefix + "-profile", choices=("basic","qlim"), required=True)
        for sp in (diff, pair):
            sp.add_argument("--" + prefix + "-revision", help="Caller-supplied revision label")
    for sp in (one, diff, pair):
        sp.add_argument("--bundle", type=Path, help="New directory for original inputs, checksums and review")
    batch = sub.add_parser("trial", help="Score an anonymous batch and record timings")
    batch.add_argument("inputs", type=Path)
    batch.add_argument("--repeats", type=int, default=11)
    explain_cmd = sub.add_parser("explain", help="Test bounded scalar restorations using an admitted, source-bound reference")
    explain_cmd.add_argument("case",type=Path)
    explain_cmd.add_argument("solution",type=Path)
    explain_cmd.add_argument("--reference",type=Path)
    explain_cmd.add_argument("--reference-case-sha256", help="Canonical SHA-256 of the original case for this reference")
    explain_cmd.add_argument("--profile",choices=("basic","qlim"),required=True)
    explain_cmd.add_argument("--bundle",type=Path)
    explain_batch = sub.add_parser("explain-trial", help="Run the preregistered counterfactual comparison on a JSON batch")
    explain_batch.add_argument("inputs",type=Path)
    for sp in (explain_cmd,explain_batch):
        sp.add_argument("--max-fields",type=int,default=12)
    for sp in (one, diff, pair, batch, explain_cmd, explain_batch):
        sp.add_argument("--tolerance", type=float, default=DEFAULT_TOL)
    args = p.parse_args(argv)
    try:
        if not math.isfinite(args.tolerance) or args.tolerance <= 0:
            raise ValueError("Tolerance must be a positive finite number")
        if args.action == "explain":
            report = explain_file(args)
            status = {"accepted":0,"inconsistent":2,"indeterminate":3}[report["decision"]]
        elif args.action == "explain-trial":
            report, status = explain_trial(args.inputs,args.tolerance,args.max_fields), 0
        elif args.action == "trial":
            if not 1 <= args.repeats <= 1001:
                raise ValueError("repeats must range from 1 to 1001")
            report = trial(args.inputs, args.tolerance, args.repeats)
            status = 0
        else:
            if args.action == "one":
                _, report, files = observation(args.case, args.solution, args.profile, args.reference, args.tolerance)
            else:
                if args.action == "pair":
                    args.old_case = args.new_case = args.case
                    args.old_profile = args.new_profile = args.profile
                report, files = run_diff(args)
            report.update(schema="adapter-review/v1", product_version=VERSION, tolerance=args.tolerance)
            if args.bundle:
                preserve(args.bundle, files, report)
            status = {"accepted": 0, "inconsistent": 2, "indeterminate": 3}[report["decision"]]
    except (TypeError, ValueError, KeyError, IndexError, ArithmeticError, OSError, AttributeError) as exc:
        report, status = {"decision": "indeterminate", "reason": str(exc)}, 3
    print(json.dumps(report, ensure_ascii=True, indent=2, allow_nan=False))
    return status


if __name__ == "__main__":
    sys.exit(main())
