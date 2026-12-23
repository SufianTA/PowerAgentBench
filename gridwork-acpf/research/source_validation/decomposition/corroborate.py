"""Independently replay the 33 frozen terminal comparisons using physical series currents."""
import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path
from zipfile import ZipFile


KEYS = ("reported_gap", "state_term", "left_export_residual", "right_export_residual")
SOURCE_MANIFEST_DIGEST = "2fa50e378da075bb877cae41a569b44d10db7622fabe3de076798f2f12d27796"
CASES = ("case89pegase", "case2746wop", "case2848rte")


def canonical(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def terminal_powers(branch, voltage, base):
    # The from-side transformer reflects voltage to the line side. The product V*I*
    # is invariant across a lossless ideal transformer, so power can be computed there.
    i, j, r, x, charging = branch[:5]
    tap, shift, online = branch[8:11]
    if not online:
        return (0j, 0j)
    u = voltage[i] / cmath.rect(tap or 1., math.radians(shift))
    v = voltage[j]
    current = (u - v) / complex(r, x)
    shunt = .5j * charging
    return (base * u * (current + u*shunt).conjugate(),
            base * v * (-current + v*shunt).conjugate())


def replay_pair(z, name, treatment, frozen):
    c = json.loads(z.read(treatment + "/input.json"))
    states = [json.loads(z.read(treatment + "/" + engine + ".state.json"))
              for engine in ("matpower", "powergrid")]
    if canonical(c) != frozen["case_sha256"] or [canonical(s) for s in states] != frozen["state_sha256"]:
        raise ValueError("Frozen source or state identity differs in " + name + "/" + treatment)
    volts = [{i: cmath.rect(v, math.radians(theta)) for i, v, theta in zip(
        s["bus_ids"], s["vm_pu"], s["va_deg"], strict=True)} for s in states]
    maxima = dict.fromkeys(KEYS, 0.)
    hits = dict.fromkeys(KEYS, 0)
    old_hits = 0
    for index, branch in enumerate(c["branch"]):
        terms = [terminal_powers(branch, v, c["baseMVA"]) for v in volts]
        for side, key in enumerate(("branch_from_mva", "branch_to_mva")):
            measured = [complex(*s[key][index]) for s in states]
            for attr in ("real", "imag"):
                left, right = [getattr(s, attr) for s in measured]
                h, j = [getattr(s[side], attr) for s in terms]
                values = [abs(item) for item in (left - right, h - j, left - h, right - j)]
                for k, value in zip(KEYS, values):
                    maxima[k] = max(maxima[k], value)
                    hits[k] += int(value > .001)
                old_hits += int(values[0] > .001 * c["baseMVA"])
    errors = {k: abs(v - frozen["max_abs"][k]) for k, v in maxima.items()}
    if hits != frozen["counts_above_threshold"] or max(errors.values()) > 1e-7:
        raise ValueError("Independent numerical replay differs beyond tolerance in " + name + "/" + treatment)
    return {"archive": name, "treatment": treatment, "stratum": frozen["stratum"],
            "components": 4 * len(c["branch"]), "max_abs": maxima, "abs_diff_vs_stored_max": errors,
            "counts_above_0p001_MW_or_MVAr": hits, "reported_gaps_above_0p001_pu": old_hits}


def run(dirs, ledger, manifest):
    expected = {f"states-{case}-{load}.zip": "primary" for case in CASES for load in (98, 100, 102)}
    expected.update({"polish-control-states.zip": "exploratory", "replay-case2848rte-100.zip": "replay"})
    originals = {item["archive_in_bundle"]: item["original_zip_sha256"]
                 for item in json.loads(manifest.read_bytes())}
    if canonical(originals) != SOURCE_MANIFEST_DIGEST:
        raise ValueError("Expected the published original archive digest roster")
    entries = json.loads(ledger.read_bytes())["pairs"]
    index = {(item["archive"], item["treatment"]): item for item in entries}
    if len(index) != 33 or len(entries) != 33:
        raise ValueError("Expected the frozen 33-pair ledger")
    result = []
    archive_ids = {}
    for name, stratum in sorted(expected.items()):
        path = next((folder/name for folder in dirs if (folder/name).is_file()), None)
        if path is None:
            raise FileNotFoundError(name)
        archive_sha = hashlib.sha256(path.read_bytes()).hexdigest()
        archive_ids[name] = {"sha256": archive_sha, "matches_original_archive_bytes": archive_sha == originals[name]}
        treatments = ("original", "max199", "five_buses") if stratum == "exploratory" else (
            "basic", "original_qlim", "widened_qlim")
        with ZipFile(path) as z:
            if len(z.namelist()) != len(set(z.namelist())):
                raise ValueError("Duplicate archive member in " + name)
            for treatment in treatments:
                row = index[name, treatment]
                if row["stratum"] != stratum:
                    raise ValueError("Unexpected study design label")
                result.append(replay_pair(z, name, treatment, row))
    summary = {}
    for group in ("primary", "exploratory", "replay"):
        subset = [r for r in result if r["stratum"] == group]
        counts = [r["counts_above_0p001_MW_or_MVAr"]["reported_gap"] for r in subset]
        historical = [r["reported_gaps_above_0p001_pu"] for r in subset]
        summary[group] = {"pairs": len(subset), "components": sum(r["components"] for r in subset),
                          "diagnostic_gap_pairs": sum(x > 0 for x in counts),
                          "diagnostic_gap_components": sum(counts),
                          "historical_gap_pairs": sum(x > 0 for x in historical),
                          "historical_gap_components": sum(historical)}
    return {"schema": "powergrid.independent-series-current-replay.v1",
            "original_archive_bytes_matched": sum(v["matches_original_archive_bytes"] for v in archive_ids.values()),
            "archives": archive_ids, "pairs_verified": len(result),
            "components_verified": sum(r["components"] for r in result),
            "maximum_abs_difference_from_stored_maxima": {k: max(r["abs_diff_vs_stored_max"][k] for r in result)
                                                           for k in KEYS},
            "summary": summary, "pairs": result}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archives", nargs="+", type=Path, help="directories containing original or restored ZIPs")
    p.add_argument("--ledger", type=Path, default=Path(__file__).with_name("ledger.json"))
    p.add_argument("--manifest", type=Path, required=True, help="released transfer archive-manifest.json")
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    payload = json.dumps(run(args.archives, args.ledger, args.manifest), indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
