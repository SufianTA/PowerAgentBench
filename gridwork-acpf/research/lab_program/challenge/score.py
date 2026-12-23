"""Score original locked predictions, including primary-location and runtime outcomes."""
import argparse
import csv
import hashlib
import json
import statistics
from pathlib import Path

METHODS=["convergence","voltage","physics_without_terminals","physics"]
NAMES=["Convergence flag","Voltage magnitude","Physics, no terminal reports","Full physics"]
DECISIONS=["accepted","inconsistent","indeterminate"]

def score(challenge,pred_file):
    inputs=(challenge/"inputs.json").read_bytes()
    key=(challenge/"key.json").read_bytes()
    assert hashlib.sha256(inputs).hexdigest()=="c7ab19baff89cc0c219cdebb4b170931dd07cb7dd271675437f23fc8676cb3b4"
    assert hashlib.sha256(key).hexdigest()=="fdd12b9a52d25edbb88e8f75084bb4bd45e6a73634a612464d0b43f525cda463"
    source={r["id"]:r for r in json.loads(inputs)}
    truth={r["id"]:r for r in json.loads(key)}
    pred=json.loads(pred_file.read_bytes())
    rows=pred["rows"]
    assert len(rows)==len(source)==len(truth)==24
    assert set(truth)=={r["id"] for r in rows}==set(source)
    assert pred["batch_sha256"]==hashlib.sha256(inputs).hexdigest()
    joined=[]
    for r in rows:
        item=truth[r["id"]]
        assert set(r["methods"])==set(METHODS)
        for method in METHODS:
            response=r["methods"][method]
            assert response["decision"] in DECISIONS
            joined.append(dict(id=r["id"],change=item["change"],expected=item["expected"],method=method,
                decision=response["decision"],decision_matches=int(response["decision"]==item["expected"]),
                primary_location=response["location"] or "",admissible_locations="|".join(item["locations"]),
                localized=(int(response["decision"]==item["expected"] and response["location"] in item["locations"])
                           if item["expected"]=="inconsistent" else ""),
                first_pass_ns=response["elapsed_ns"],repeat_median_ns=response["median_ns"]))
    reports={}
    for method in METHODS:
        m=[r for r in joined if r["method"]==method]
        confusion={e:{d:sum(r["expected"]==e and r["decision"]==d for r in m) for d in DECISIONS} for e in DECISIONS}
        timings=[r["repeat_median_ns"]/1000 for r in m]
        cold=[r["first_pass_ns"]/1000 for r in m]
        reports[method]=dict(
            confusion=confusion,correct=sum(r["decision_matches"] for r in m),
            false_accept_unsafe=confusion["inconsistent"]["accepted"]+confusion["indeterminate"]["accepted"],
            false_reject_valid=confusion["accepted"]["inconsistent"],unsupported_abstained=confusion["indeterminate"]["indeterminate"],
            valid_accepted=confusion["accepted"]["accepted"],inconsistent_detected=confusion["inconsistent"]["inconsistent"],
            inconsistent_primary_located=sum(r["localized"] for r in m if r["expected"]=="inconsistent"),
            per_case_repeat_median_us=dict(median=statistics.median(timings),minimum=min(timings),maximum=max(timings)),
            per_case_first_pass_us=dict(median=statistics.median(cold),minimum=min(cold),maximum=max(cold)))
    return joined,dict(methods=reports,test_cases=24,group_size=8,python=pred["python"],platform=pred["platform"],
                       repeats=pred["repeats"],input_sha256=pred["batch_sha256"],
                       predictions_sha256=hashlib.sha256(pred_file.read_bytes()).hexdigest(),predictions_commit="f6b217c39ad9347acfc470e803038a2006d5091f",
                       key_commitment="8c367eb9db8db752f127d34f22aeaf16a3d932b2",key_disclosure="5017b490f8cf1cc9f695a0e28a9b3e734f1cf20d")

def figure(summary,out):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib import rcParams
    import numpy as np
    rcParams["svg.fonttype"]="none"
    rcParams["svg.hashsalt"]="gridwork-24-locked"
    fields=["valid_accepted","inconsistent_detected","unsupported_abstained","inconsistent_primary_located"]
    values=np.array([[summary["methods"][m][f] for f in fields] for m in METHODS])
    fig,ax=plt.subplots(figsize=(8.8,3.5))
    ax.imshow(values,cmap="Blues",vmin=-1,vmax=9,aspect="auto")
    for r in range(4):
        for c in range(4):
            v=int(values[r,c]);ax.text(c,r,f"{v} / 8",ha="center",va="center",fontsize=12,color="white" if v>=5 else "#12263a")
    ax.set_yticks(range(4),labels=NAMES,size=10)
    ax.set_xticks(range(4),labels=["Valid outputs\naccepted","Invalid outputs\nflagged","Unsupported cases\nrecognized","Invalid outputs\ncorrectly localized"],size=9)
    ax.xaxis.tick_top();ax.tick_params(length=0,pad=5)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title("First-pass outcomes on the 24 concealed cases",loc="left",pad=17,fontsize=15)
    fig.text(.02,.04,"Each column has eight cases. Localization scores the first reported source bus or terminal.",fontsize=9,color="#344558")
    fig.subplots_adjust(left=.30,right=.985,bottom=.13,top=.74)
    fig.savefig(out,format="svg",metadata={"Date":None})
    plt.close(fig)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("predictions",type=Path)
    ap.add_argument("--challenge",type=Path,default=Path(__file__).resolve().parent)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--figure",action="store_true")
    args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    rows,summary=score(args.challenge,args.predictions)
    (args.out/"score.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
    with (args.out/"first_pass.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader();writer.writerows(rows)
    if args.figure:
        figure(summary,args.out/"first_pass.svg")
    for k,v in summary["methods"].items():
        print(k, v["correct"],v["false_accept_unsafe"],v["false_reject_valid"],v["unsupported_abstained"],
              v["inconsistent_detected"],v["inconsistent_primary_located"],v["per_case_repeat_median_us"])
