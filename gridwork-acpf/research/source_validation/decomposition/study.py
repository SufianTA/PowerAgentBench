"""Reproduce the complete, prespecified terminal decomposition from the transfer archives."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from zipfile import ZipFile

from decompose import Unavailable, decompose


CASES = ("case89pegase", "case2746wop", "case2848rte")
PANEL = {f"states-{case}-{pct}.zip": "primary" for case in CASES for pct in (98,100,102)}
PANEL.update({"replay-case2848rte-100.zip":"replay", "polish-control-states.zip":"exploratory"})


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(z, name):
    return json.loads(z.read(name))


def collect(dirs):
    results = []
    for name, design in sorted(PANEL.items()):
        path = next((d/name for d in dirs if (d/name).is_file()), None)
        if path is None:
            raise FileNotFoundError(name)
        with ZipFile(path) as z:
            if design == "exploratory":
                study = read(z, "intervention.json")
                blocks = [(c["treatment"],c["cells"],c["pair"]) for c in study["conditions"]]
                expected = {"original","max199","five_buses"}
            else:
                study = read(z, "stratum.json")
                blocks = [(p["treatment"],[r for r in study["cells"] if r["treatment"] == p["treatment"]],p)
                          for p in study["pairs"]]
                expected = {"basic","original_qlim","widened_qlim"}
            require(len(blocks)==3 and {t for t,_,_ in blocks}==expected, "incomplete design: "+name)
            for t,cells,old in sorted(blocks):
                prefix = t+"/"
                case = read(z,prefix+"input.json")
                ids = digest(case)
                states, decisions, hashes = [], [], []
                require(sorted(r["engine"] for r in cells)==["matpower","powergrid"],"engine identity mismatch")
                for engine in ("matpower","powergrid"):
                    cell = next(c for c in cells if c["engine"]==engine)
                    st = read(z,prefix+engine+".state.json")
                    receipt = read(z,prefix+engine+".http.json")
                    state_sha = digest(st)
                    req = digest({"profile":cell["profile"],"case":case,"solution":st})
                    require(ids==cell["source_case_sha256"] and state_sha==cell["state_sha256"] and
                            req==receipt["request_sha256"]==cell["http_request_sha256"] and
                            receipt["decision"]==cell["decision"], "source/state/audit provenance mismatch")
                    states.append(st)
                    decisions.append(receipt["decision"])
                    hashes.append(state_sha)
                try:
                    res = decompose(case,*states)
                except (Unavailable, ArithmeticError) as exc:
                    res = {"status":"unavailable","reason":str(exc)}
                if res["status"]=="compared":
                    require(math.isclose(res["max_abs"]["reported_gap"]/case["baseMVA"],
                                         old["max_terminal_component_pu"],rel_tol=1e-12,abs_tol=1e-15),
                            "original published peak is not reproduced")
                results.append({"archive":name,"stratum":design,"treatment":t,"case_sha256":ids,
                                "state_sha256":hashes,"full_decisions":decisions,**res})
    return results


def summarize(rows):
    result = {}
    for stratum in ("primary","exploratory","replay"):
        subset = [r for r in rows if r["stratum"]==stratum]
        ok = [r for r in subset if r["status"]=="compared"]
        result[stratum] = {"pairs":len(subset),"compared":len(ok),
                           "terminal_components":sum(r["components"] for r in ok),
                           "pairs_with_any_full_indeterminate":sum("indeterminate" in r["full_decisions"] for r in ok),
                           "pairs_above_0p001":{k:sum(r["counts_above_threshold"][k]>0 for r in ok)
                                                for k in ("reported_gap","state_term","left_export_residual","right_export_residual")},
                           "max_abs":{k:max((r["max_abs"][k] for r in ok),default=None)
                                      for k in ("reported_gap","state_term","left_export_residual","right_export_residual","closure_error")}}
    return result


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archives",nargs="+",type=Path,help="directories; restored Polish directory first")
    ap.add_argument("--output",required=True,type=Path)
    args=ap.parse_args()
    rows=collect(args.archives)
    summary=summarize(rows)
    args.output.write_text(json.dumps({"left":"matpower","right":"powergrid","summary":summary,"pairs":rows},
                                      indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(summary,indent=2))
