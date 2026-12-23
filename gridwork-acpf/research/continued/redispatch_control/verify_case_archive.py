"""Independently check the plain MATPOWER matrices distributed inside the ZIP."""

from hashlib import sha256
import re
from zipfile import ZipFile


def read_matrix(text, name):
    match = re.search(rf"^mpc\.{name}\s*=\s*\[(.*?)\];", text, re.MULTILINE | re.DOTALL)
    if match is None:
        raise ValueError(f"Missing MATPOWER matrix {name}")
    plain = "\n".join(line.partition("%")[0] for line in match[1].splitlines())
    return [[float(x) for x in row.split()] for row in plain.split(";") if row.strip()]


def verify_case_archive(folder, evidence):
    hashes = evidence["derived_input_hashes"]
    original = evidence["original"]
    state = evidence["state"]
    starts = dict(zip(state["bus_ids"], state["vm"], strict=True))
    expected_bus = [r[:] for r in original["bus"]]
    expected_gen = [r[:] for r in original["gen"]]
    for row, vm, va in zip(expected_bus, state["vm"], state["va"], strict=True):
        row[7:9] = [vm, va]
    for row, solved in zip(expected_gen, state["gen"], strict=True):
        if row[7] > 0:
            row[1:3] = solved
            row[5] = starts[row[0]]
    group = [i for i, row in enumerate(expected_gen) if row[0] == 101]
    if len(group) != 4:
        raise ValueError("Unexpected bus-101 generator roster")

    with ZipFile(folder / "PowerGrid_RTS73_Redispatch_Cases.zip") as archive:
        assert set(archive.namelist()) == set(hashes) | {"PGLIB_LICENSE.txt", "README.md"}
        assert archive.read("README.md").decode().splitlines() == (folder / "CASE_GUIDE.md").read_text(encoding="utf-8").splitlines()
        assert archive.read("PGLIB_LICENSE.txt").decode().splitlines() == (folder / "PGLIB_LICENSE.txt").read_text(encoding="utf-8").splitlines()
        for filename, digest in hashes.items():
            raw = archive.read(filename)
            assert sha256(raw).hexdigest() == digest
            text = raw.decode()
            assert text.startswith(evidence["original_attribution"])
            assert evidence["pglib"] in text and "CC BY 4.0" in text
            assert "function mpc = " + filename.removesuffix(".m") in text
            assert re.search(r"mpc\.version\s*=\s*'2'\s*;", text)
            assert float(re.search(r"mpc\.baseMVA\s*=\s*([\d.]+)\s*;", text)[1]) == original["baseMVA"]
            order = list(range(len(expected_gen)))
            if filename == "rts73_redispatched_reverse.m":
                for target, source in zip(group, reversed(group), strict=True):
                    order[target] = source
            else:
                assert filename == "rts73_redispatched.m"
            assert read_matrix(text, "bus") == expected_bus
            assert read_matrix(text, "gen") == [expected_gen[i] for i in order]
            assert read_matrix(text, "gencost") == [original["gencost"][i] for i in order]
            assert read_matrix(text, "branch") == original["branch"]
