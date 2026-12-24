"""Time fresh benchmark processes and compare outputs at both single and combined revisions."""
import argparse
import hashlib
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path


TASK = Path("benchmarks/steady/n2_contingency_search")
MODULE = Path("n2_contingency_search/steady_state_agentic.py")


def measure_case(seed, source, combined):
    from n2_contingency_search import steady_state_agentic as grid

    if combined:
        case = grid.make_n2_case(source, seed)
    else:
        case = grid.load_case39_dc(variant_seed=seed)
    pairs = grid.contingency_space(case)
    oracle = grid.evaluate_contingencies(case, pairs)
    timed = time.perf_counter()
    result = grid.HybridToolAgent(80, 20).run(case, pairs)
    search_seconds = time.perf_counter() - timed
    score = grid.score_agent(case,result,oracle,top_m=20)
    if combined:
        from n2_contingency_search.contingency_coverage import ConnectivityReport
        score.update(ConnectivityReport(case,oracle,20).score(result))
    payload = {"validated":list(result.validated.items()), "reported":result.reported,
               "budget":result.validation_budget,"scores":score}
    digest=hashlib.sha256(json.dumps(payload,sort_keys=True,allow_nan=False).encode()).hexdigest()
    print(json.dumps({"digest":digest,"search_seconds":search_seconds,
                      "validated":len(result.validated),"reported":len(result.reported),"scores":score}))


def run_process(tree,seed,source,combined):
    env=dict(os.environ, PYTHONPATH=str((tree/TASK).resolve()))
    args=[sys.executable,str(Path(__file__).resolve()),"--child","--seed",str(seed),"--source",source]
    if combined:
        args.append("--combined")
    start=time.perf_counter()
    raw=subprocess.run(args,env=env,check=True,capture_output=True,text=True)
    elapsed=time.perf_counter()-start
    row=json.loads(raw.stdout.splitlines()[-1])
    row["process_seconds"]=elapsed
    return row


def check_solves(tree,source,expected):
    cmd="""from n2_contingency_search import steady_state_agentic as g
c = g.make_n2_case(SOURCE,1000) if hasattr(g,'make_n2_case') else g.load_case39_dc(variant_seed=1000)
pairs = g.contingency_space(c)
original = g.dc_power_flow
counts = [0,0]
def tracked(c,outage=(),**kw):
    counts[bool(outage)] += 1
    return original(c,outage,**kw)
g.dc_power_flow=tracked
r=g.HybridToolAgent(80,20).run(c,pairs)
assert counts == [EXPECTED,80], counts
print(counts)"""
    cmd=cmd.replace("SOURCE",repr(source)).replace("EXPECTED",str(expected))
    subprocess.run([sys.executable,"-c",cmd],env=dict(os.environ,PYTHONPATH=str((tree/TASK).resolve())),check=True)


def combine():
    # Compose the exact production search and coverage modules in separate local checkouts.
    # CLI/docs overlap is outside the measured programmatic entry point.
    for directory in ("combined-before","combined-after"):
        shutil.copytree("model",directory,ignore=shutil.ignore_patterns(".git","__pycache__"))
        dst=Path(directory)/TASK
        shutil.copy2(Path("coverage")/TASK/"n2_contingency_search/contingency_coverage.py",dst/"n2_contingency_search")
        shutil.copy2(Path("coverage")/TASK/"tests/test_anytime_risk.py",dst/"tests/test_coverage_draft.py")
    before,after=Path("combined-before"),Path("combined-after")
    subprocess.run(["git","merge-file",str(after/TASK/MODULE),str(Path("original")/TASK/MODULE),
                    str(Path("candidate")/TASK/MODULE)],check=True)
    shutil.copy2(Path("candidate")/TASK/"tests/test_screening.py",after/TASK/"tests")
    subprocess.run([sys.executable,"-m","pytest","-q"],cwd=after/TASK,
                   env=dict(os.environ,PYTHONPATH=str((after/TASK).resolve())),check=True)
    return before,after


def compare():
    before,after=combine()
    results={"platform":platform.platform(),"python":sys.version,"timing_scope":"one fresh process per observation: interpreter, imports, case load, exhaustive oracle, Hybrid search, score, small JSON output",
             "base_vs_candidate":[],"combined":[]}
    for seed in (1000,1001,1002,1003):
        trees=[("base",Path("original")),("candidate",Path("candidate"))]
        if seed%2:
            trees.reverse()
        trials={label:run_process(tree,seed,"case39",False) for label,tree in trees}
        assert trials["base"]["digest"]==trials["candidate"]["digest"]
        results["base_vs_candidate"].append({"seed":seed,**{k:{f:r[f] for f in ("digest","process_seconds","search_seconds","validated","reported")} for k,r in trials.items()}})
    for source in ("case39","case39-control","case39-lpf"):
        for seed in (1000,1001):
            l,r=[run_process(tree,seed,source,True) for tree in (before,after)]
            assert l["digest"]==r["digest"]
            results["combined"].append({"source":source,"seed":seed,"digest":l["digest"],
                    "validated":l["validated"],"reported":l["reported"],
                    "connected_found":l["scores"]["connected_top_found"],"connected_validated":l["scores"]["connected_validated"]})
        check_solves(before,source,5175)
        check_solves(after,source,1)
    results["search_intact_solves_before_after"]=[5175,1]
    results["search_outage_solves_before_after"]=[80,80]
    for field in ("search_seconds","process_seconds"):
        results["median_paired_speedup_"+field]=statistics.median(row["base"][field]/row["candidate"][field] for row in results["base_vs_candidate"])
    Path("result-24.json").write_text(json.dumps(results,indent=2)+"\n")
    print("MEASURED "+json.dumps(results))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("draft",nargs="?")
    parser.add_argument("--child",action="store_true")
    parser.add_argument("--combined",action="store_true")
    parser.add_argument("--seed",type=int)
    parser.add_argument("--source")
    opts=parser.parse_args()
    if opts.child:
        measure_case(opts.seed,opts.source,opts.combined)
    else:
        compare()
