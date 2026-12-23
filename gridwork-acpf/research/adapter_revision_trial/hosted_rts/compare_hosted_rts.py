"""Independently compare the two private RTS24 exports. Outputs contain numerical evidence only."""
import argparse
import cmath
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
from zipfile import ZipFile

CASE_SHA = "a383a9001fd03ab54b2bc590364a71119fd07e82ab814adfd824ce08f9eb26ce"
GIT_BLOB = "862c195c98e319e858829ebc0dea0f928694b71d"
FAMILIES = ("matpower", "pandapower")


def official_case(path):
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != CASE_SHA:
        raise ValueError("Input differs from the submitted public MATPOWER 8.1 RTS24 case")
    text = re.sub(r"%[^\n]*", "", source.decode())
    data = {"version": "2", "baseMVA": float(re.search(r"mpc\.baseMVA\s*=\s*([\d.eE+-]+)", text)[1])}
    for name in ("bus", "gen", "branch"):
        block = re.search(r"mpc\." + name + r"\s*=\s*\[(.*?)\]", text, re.DOTALL)[1]
        data[name] = [[float(v) for v in row.split()] for row in block.split(";") if row.strip()]
    return data


def rows(archive, family, name):
    path = family + "/" + name + ".csv"
    return list(csv.DictReader(io.StringIO(archive.read(path).decode("utf-8-sig"))))


def parse_number(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Nonfinite hosted result")
    return result


def pqp(row, p, q):
    return complex(parse_number(row[p]), parse_number(row[q]))


def maxpq(z):
    return max(abs(z.real), abs(z.imag))


def angle_diff(a, b):
    return abs(math.remainder(a - b, 360))


def load_hosted(z, family, case):
    labels = [int(v[0]) for v in case["bus"]]
    bus = {}
    for row in rows(z, family, "bus"):
        n = int(row["bus"])
        if n in bus:
            raise ValueError("Repeated hosted bus")
        bus[n] = [parse_number(row["vm_pu"]), parse_number(row["va_deg"])]
    if set(bus) != set(labels):
        raise ValueError("Bus labels mismatch")

    by_name = {}
    for row in rows(z, family, "branch"):
        label = row["branch"]
        if label in by_name:
            raise ValueError("Repeated hosted branch ID")
        by_name[label] = [pqp(row, "p_from_mw", "q_from_mvar"), pqp(row, "p_to_mw", "q_to_mvar")]
    branch_keys, used = [], Counter()
    signatures = defaultdict(list)
    for row in case["branch"]:
        pair = (int(row[0]), int(row[1]))
        signatures[pair].append(row[2:13])
        base = f"{pair[0]}-{pair[1]}"
        used[base] += 1
        branch_keys.append(base if used[base] == 1 else f"{base}-{used[base]}")
    if set(by_name) != set(branch_keys):
        raise ValueError("Hosted branch IDs do not exactly match all ordered source endpoint labels")
    for pair, group in signatures.items():
        if len(group) > 1 and any(row != group[0] for row in group):
            raise ValueError("Parallel branch identities require stronger provenance")
    expected = Counter(int(g[0]) for g in case["gen"] if g[7] > 0)
    seen, gen_ids, generation = Counter(), set(), defaultdict(complex)
    for row in rows(z, family, "gen"):
        match = re.fullmatch(r"bus-(\d+)(?:-\d+)?", row["gen"])
        if not match or row["gen"] in gen_ids:
            raise ValueError("Unknown or repeated hosted generator label")
        gen_ids.add(row["gen"])
        n = int(match[1])
        seen[n] += 1
        generation[n] += pqp(row, "p_mw", "q_mvar")
    if expected != seen:
        raise ValueError("Source and hosted online generator counts differ at one or more buses")
    return {"bus_ids": labels, "vm_pu": [bus[n][0] for n in labels], "va_deg": [bus[n][1] for n in labels],
            "generation": [generation[n] for n in labels], "branch_keys": branch_keys,
            "flow": [by_name[key] for key in branch_keys],
            "parallel_groups": [list(pair) for pair, group in signatures.items() if len(group) > 1]}


def independent(case, solution):
    volts = {n: cmath.rect(m, math.radians(a)) for n, m, a in
             zip(solution["bus_ids"], solution["vm_pu"], solution["va_deg"])}
    net = defaultdict(complex)
    branch = []
    for i, row in enumerate(case["branch"]):
        f, t = map(int, row[:2])
        y = 1 / complex(row[2], row[3])
        tap = cmath.rect(row[8] or 1., math.radians(row[9]))
        diagonal = y + .5j * row[4]
        vf, vt = volts[f], volts[t]
        sf = vf * (diagonal * vf / abs(tap) ** 2 - y * vt / tap.conjugate()).conjugate()
        st = vt * (-y * vf / tap + diagonal * vt).conjugate()
        if row[10] <= 0:
            sf, st = 0j, 0j
        sf, st = sf * case["baseMVA"], st * case["baseMVA"]
        net[f] += sf
        net[t] += st
        rawf, rawt = solution["flow"][i]
        branch.append({"row_1based": i + 1, "label": solution["branch_keys"][i],
                       "from_bus": f, "to_bus": t,
                       "max_component_residual_pu": max(maxpq(rawf - sf), maxpq(rawt - st)) / case["baseMVA"]})
    bus_rows = []
    for i, b in enumerate(case["bus"]):
        n = int(b[0])
        reconstructed = net[n] + complex(b[2], b[3]) + complex(b[4], -b[5]) * abs(volts[n]) ** 2
        mismatch = reconstructed - solution["generation"][i]
        bus_rows.append({"bus": n, "active_residual_mw": mismatch.real, "reactive_residual_mvar": mismatch.imag})
    return {"max_terminal_component_pu": max(r["max_component_residual_pu"] for r in branch),
            "max_nodal_component_pu": max(max(abs(r["active_residual_mw"]), abs(r["reactive_residual_mvar"]))
                                          for r in bus_rows) / case["baseMVA"],
            "branch_residuals": branch, "bus_residuals": bus_rows}


def archived(sol, official):
    if sol["bus_ids"] != [int(b[0]) for b in official["bus"]] or len(sol["branch_from_mva"]) != len(official["branch"]):
        raise ValueError("Case or source-ordered archived result mismatch")
    return {"bus_ids": sol["bus_ids"], "vm_pu": sol["vm_pu"], "va_deg": sol["va_deg"],
            "generation": [complex(*g) for g in sol["generation_by_bus_mva"]],
            "flow": [[complex(*f), complex(*t)] for f, t in zip(sol["branch_from_mva"], sol["branch_to_mva"])]}


def differences(a, b, base):
    if a["bus_ids"] != b["bus_ids"] or len(a["flow"]) != len(b["flow"]):
        raise ValueError("Unpaired vectors")
    components = []
    for index, (a_row, b_row) in enumerate(zip(a["flow"], b["flow"])):
        for side, first, second in zip(("from", "to"), a_row, b_row):
            for name, unit, signed in (("P", "MW", first.real - second.real),
                                       ("Q", "MVAr", first.imag - second.imag)):
                components.append({"source_row_1based": index + 1, "source_label": a["branch_keys"][index],
                                   "end": side, "quantity": name, "unit": unit, "signed_a_minus_b": signed})
    worst = max(components, key=lambda c: abs(c["signed_a_minus_b"]))
    terminal = [max(maxpq(x - y) for x, y in zip(a_row, b_row)) for a_row, b_row in zip(a["flow"], b["flow"])]
    bus = [abs(x - y) for x, y in zip(a["vm_pu"], b["vm_pu"])]
    return {"max_vm_pu": max(bus), "max_vm_bus": a["bus_ids"][bus.index(max(bus))],
            "max_angle_deg": max(angle_diff(x, y) for x, y in zip(a["va_deg"], b["va_deg"])),
            "max_bus_generation_component_mva": max(maxpq(x - y) for x, y in zip(a["generation"], b["generation"])),
            "worst_terminal": worst,
            "max_abs_p_mw": max(abs(c["signed_a_minus_b"]) for c in components if c["quantity"] == "P"),
            "max_abs_q_mvar": max(abs(c["signed_a_minus_b"]) for c in components if c["quantity"] == "Q"),
            "max_terminal_component_mva": max(terminal), "max_terminal_component_pu": max(terminal) / base,
            "max_terminal_source_row_1based": terminal.index(max(terminal)) + 1}


def run(args):
    official = official_case(args.input_case)
    with ZipFile(args.original) as z:
        raw = json.loads(z.read("3.5.6.json"))
    native_case = raw["cases"]["case24_ieee_rts"]
    dimensions = {"bus": 13, "gen": 10, "branch": 13}
    for key, width in dimensions.items():
        source = [r[:width] for r in official[key]]
        if len(source) != len(native_case[key]) or source != [r[:width] for r in native_case[key]]:
            raise ValueError(f"Submitted MATPOWER and archived PYPOWER {key} models differ")
    if official["baseMVA"] != native_case["baseMVA"]:
        raise ValueError("Base power differs")
    basic = next(s for s in raw["states"] if (s["network"], s["profile"]) == ("case24_ieee_rts", "basic"))
    with ZipFile(args.adapted) as z:
        controls = json.loads(z.read("3.5.6.json"))["controls"]
    fixed = next(s for s in controls if s["profile"] == "basic" and
                 s["controls"] == {"tap": True, "aggregate_pv": False})
    native = {"native_defaults_3.5.6": archived(basic["solution"], official),
              "native_tap_normalized_3.5.6": archived(fixed["solution"], official)}
    with ZipFile(args.hosted) as z:
        manifest = json.loads(z.read("manifest.json"))
        if manifest.get("profile") != "pf-basic-v1" or set(manifest.get("solvers", [])) != set(FAMILIES):
            raise ValueError("Hosted profile or solver families differ")
        for family in FAMILIES:
            if json.loads(z.read(family + "/verification.json")).get("status") != "verified":
                raise ValueError("Missing verified hosted solver outcome")
        required_units = {"vm_pu": "per unit", "va_deg": "degrees", "p_mw": "MW", "q_mvar": "Mvar",
                          "p_from_mw": "MW", "p_to_mw": "MW", "q_from_mvar": "Mvar", "q_to_mvar": "Mvar"}
        if any(manifest.get("units", {}).get(k) != v for k, v in required_units.items()):
            raise ValueError("Hosted physical units differ")
        exports = {name: load_hosted(z, name, official) for name in FAMILIES}
    base = official["baseMVA"]
    return {"schema": 1, "case": "MATPOWER 8.1 case24_ieee_rts", "submitted_case_sha256": CASE_SHA,
            "upstream_case_git_blob": GIT_BLOB, "profile": "pf-basic-v1", "base_mva": base,
            "source_fields_matched": {k: [len(official[k]), v] for k, v in dimensions.items()},
            "identities": {"buses": len(official["bus"]), "branches": len(official["branch"]),
                           "online_generators_aggregated_by_source_bus": sum(r[7] > 0 for r in official["gen"]),
                           "electrically_identical_parallel_endpoint_groups": exports["matpower"]["parallel_groups"]},
            "source_reconstruction": {k: independent(official, s) for k, s in exports.items()},
            "pairwise_hosted": differences(exports["matpower"], exports["pandapower"], base),
            "hosted_to_local": {k: {v: differences(s, solution, base) for v, solution in native.items()}
                                for k, s in exports.items()}}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("input_case", "hosted", "original", "adapted", "output"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = run(args)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"physics": {n: {k: v for k, v in r.items() if k.startswith("max_")}
                                  for n, r in result["source_reconstruction"].items()},
                      "hosted_pair": result["pairwise_hosted"], "local": result["hosted_to_local"]}, indent=2))
