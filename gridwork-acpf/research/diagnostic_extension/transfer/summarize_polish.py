"""Score the Polish follow-up directly from its three original Actions ZIP files."""
from argparse import ArgumentParser
import json
from pathlib import Path
from zipfile import ZipFile

from verify_archives import validate


def summarize(directory):
    result = []
    scores = {}
    for percent in (98, 100, 102):
        with ZipFile(directory / f"states-case2746wop-{percent}.zip") as archive:
            trial = json.loads(archive.read("stratum.json"))
            src = json.loads(archive.read("basic/input.json"))
        refs = [int(b[0]) for b in src["bus"] if b[1] == 3]
        gens = [(i,g) for i,g in enumerate(src["gen"],1) if g[7] > 0 and int(g[0]) in refs]
        limits = [sum(g[j] for _,g in gens) for j in (4,3)]
        if refs != [28] or [i for i,_ in gens] != [9,10] or limits != [-20,440]:
            raise ValueError("Reference identity or capabilities differ from the registered source fixture")
        cells = {r["treatment"]:r for r in trial["cells"] if r["engine"] == "matpower"}
        pairs = {p["treatment"]:p for p in trial["pairs"]}
        def complete(t):
            return pairs[t]["statuses"] == ["converged","converged"]
        def trace(t):
            r = cells[t]
            return r.get("native_reference_trace",{}).get("switches")
        q = cells["basic"].get("reference_output",{}).get("qg_mvar")
        flag = None if q is None else (q<limits[0]-1e-4 or q>limits[1]+1e-4)
        actual = trace("original_qlim")
        self_gap = trial["matpower_before_vs_after"]
        scores[str(percent)] = {
            "W1_basic_converges_and_agrees":complete("basic") and not pairs["basic"]["material"],
            "W2_Q_pairs_converge_keep_ref_and_agree":all(complete(t) and trace(t) == [] and not pairs[t]["material"] for t in ("original_qlim","widened_qlim")),
            "W3_basic_reference_inside":None if flag is None else not flag,
            "W3_basic_reference_q_mvar":q,"W3_predict_change":flag,"W3_actual_change":None if actual is None else bool(actual),
            "W3_agreement":None if flag is None or actual is None else flag==bool(actual),
            "W4_native_widening_immaterial":None if self_gap is None else not self_gap["material"]}
        result.append(trial)
    out = {"predictions":scores,"strata":result}
    count = validate(out,directory)
    print(f"Independently verified {count} native Polish states and their receipts.")
    return out


if __name__ == "__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("archive_dir",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    a.output.write_text(json.dumps(summarize(a.archive_dir),indent=2,allow_nan=False)+"\n",encoding="utf-8")
