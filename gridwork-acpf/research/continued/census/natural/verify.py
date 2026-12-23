"""Check frozen case selection, availability and reported differences; optionally use native arrays."""
import argparse
import json
import math
from pathlib import Path


HERE = Path(__file__).resolve().parent
EXCLUDE = ("2312_goc", "2383wp_k", "2848_rte", "2853_sdet", "2869_pegase")
PAIRS = (("stock","matpower"), ("patched","matpower"), ("patched","stock"))


def verify(artifact=None):
    receipt = json.loads((HERE/"results.json").read_bytes())
    census = json.loads((HERE.parent/"census.json").read_bytes())["cases"]
    measured = [r for r in census if r["outcome"] == "assessed"]
    old = {r["topology_sha256"] for r in measured if r["buses"] <= 2000
           or r["path"] in {f"pglib_opf_case{s}.m" for s in EXCLUDE}}
    eligible = [r for r in measured if 2000 < r["buses"] <= 12000 and r["topology_sha256"] not in old]
    expected = []
    for family in sorted({r["family"] for r in eligible if r["positive"]}):
        pos = min([r for r in eligible if r["positive"] and r["family"] == family],
                  key=lambda r: (r["buses"], r["path"]))
        expected.append(pos)
        neg = sorted([r for r in eligible if not r["positive"] and r["family"] == family],
                     key=lambda r: (abs(r["buses"]-pos["buses"]),r["path"]))
        expected.extend(neg[:1])
    assert [r["path"] for r in expected] == [r["path"] for r in receipt["selected"]]
    for case, frozen in zip(receipt["selected"], expected):
        assert all(case[key] == frozen[key] for key in ("positive","source_sha256","topology_sha256","family","buses"))
        assert case["exposed_buses"] == len(frozen["exposed_buses"])
        for arm in ("stock","patched","matpower"):
            assert case["native"][arm]["status"] in ("assessed","unavailable")
            if case["native"][arm]["status"] == "unavailable":
                assert case["native"][arm]["reason"]
        for a,b in PAIRS:
            comp = case["comparisons"][a+"_versus_"+b]
            observed = all(case["native"][v]["status"] == "assessed" for v in (a,b))
            assert (comp is not None) == observed
            if not observed:
                continue
            assert 0 <= comp["max_vm_pu"] < math.inf and 0 <= comp["max_terminal_pu"] < math.inf
            assert comp["agreement"] == (max(comp["max_vm_pu"],comp["max_terminal_pu"]) <= 1e-6)
            if artifact:
                import numpy as np
                stem = Path(case["path"]).stem
                with np.load(artifact / f"{stem}-{a}.npz") as x, np.load(artifact / f"{stem}-{b}.npz") as y:
                    assert np.array_equal(x["bus_ids"], y["bus_ids"]) and np.array_equal(x["pairs"], y["pairs"])
                    v = np.abs(x["vm"] - y["vm"])
                    p = np.abs(x["power"] - y["power"])
                    i,j = np.unravel_index(p.argmax(),p.shape)
                    assert float(v.max()) == comp["max_vm_pu"] and int(x["bus_ids"][v.argmax()]) == comp["worst_vm_bus"]
                    assert float(p.max()) == comp["max_terminal_pu"] and int(i)+1 == comp["worst_terminal_row_1based"]
                    assert ("p_from","q_from","p_to","q_to")[j] == comp["worst_terminal_field"]
    print("Verified selection, native availability and numerical endpoints for", len(expected), "source files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", type=Path, help="Directory of original named native NPZ results")
    verify(parser.parse_args().artifact)
