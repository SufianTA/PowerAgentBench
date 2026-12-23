"""Exercise all four randomized sequences with scripted synthetic responses."""
import argparse
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from statistics import median

from pilot import review
from rehearsal_forms import forms
from study import BREAK, CAP, Session, analyze, close_cohort, enroll, import_scoring, initialize, open_db, write_scoring

class Clock:
    def __init__(self):
        self.t=1000.0
    def __call__(self):
        return self.t
    def step(self,seconds):
        self.t+=seconds

def run(reviewer):
    with TemporaryDirectory() as tmp:
        root=Path(tmp); dbfile=root/"study.sqlite"; clock=Clock()
        data=forms(); initialize(dbfile,data,"rehearsal",reviewer,7421)
        planned={}
        native={}
        for t in data["tasks"]:
            r=review(t,reviewer)
            if r["decision"]!=t["key"]["decision"]:raise AssertionError(f"Bad fixture {t['id']}: {r['decision']}")
            native[t["id"]]=r["decision"]
        with open_db(dbfile) as db:
            for i in range(12):
                code=f"P{i+1:02d}";enroll(db,code,"scripted dry run",True)
                s=Session(db,code,clock)
                s.train()
                for slot in range(1,7):
                    if slot==4:clock.step(BREAK+1)
                    s.start(slot)
                    task,arm=s.material(slot)
                    if i==0 and slot==1:
                        planned[code,slot]=(arm,CAP)
                        clock.step(CAP+5); s.state();continue
                    duration=40.0+i+slot # arbitrary input to test the estimator
                    clock.step(duration)
                    ans=task["key"]["decision"]
                    if i==1 and slot==1:ans="inconsistent" if ans=="accepted" else "accepted"
                    assisted=i==2 and slot==1
                    planned[code,slot]=(arm,duration if ans==task["key"]["decision"] and not assisted else CAP)
                    s.submit(slot,ans,"Fixture reference calculation recorded.",assisted=assisted)
                if s.state()["state"]!="done":raise AssertionError("Unexpected open slot")
                s.close()
            close_cohort(db,"Automated rehearsal; no humans participated")
            scores=root/"rubric.csv";write_scoring(db,scores)
            with scores.open(newline="",encoding="utf-8") as f:rows=list(csv.DictReader(f))
            for r in rows:r["evidence_met"]="1"
            with scores.open("w",newline="",encoding="utf-8") as f:
                w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
            import_scoring(db,scores)
            report=analyze(db)
            observed={(r["participant"],r["slot"]):(r["arm"],r["capped_score_s"]) for r in report["rows"]}
            if observed!=planned:raise AssertionError("Capped scores differ from the scripted trial outcomes")
            paired={}
            for (code,slot),(arm,score) in planned.items():
                signed=score if arm=="reviewer" else -score
                paired[code]=paired.get(code,0)+signed
            expected={code:total/3 for code,total in paired.items()}
            recorded={r["participant"]:r["reviewer_minus_usual_s"] for r in report["paired"]}
            if expected.keys()!=recorded.keys() or any(abs(expected[k]-recorded[k])>1e-8 for k in expected):
                raise AssertionError("Individual paired estimates differ from the scripted trial outcomes")
            if abs(median(expected.values())-report["median_paired_difference_s"])>1e-8:
                raise AssertionError("Cohort estimator does not match the scripted paired differences")
            return {"mode":report["mode"],"human_participants":0,"timing_source":"scripted virtual clock; not a productivity measurement",
                "trial_slots":len(report["rows"]),"score_ids_locked":len(rows),"paired_records":len(report["paired"]),
                "timeouts":report["state_counts"].get("timeout",0),"assisted":sum(r["assisted"] for r in report["rows"]),
                "incorrect_submitted":sum(r["grade"]==0 for r in report["rows"]),
                "native_reviewer_decisions":native,"allocation_counts":{str(k):v for k,v in db.execute("SELECT seq,COUNT(*) FROM people GROUP BY seq")},
                "independently_checked_capped_scores":len(planned),"independently_checked_pairs":len(expected),
                "estimator_independent_recalculation":"matched","reviewer_sha256":report["reviewer_sha256"],"forms_sha256":report["forms_sha256"]}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("reviewer",type=Path);p.add_argument("--output",type=Path)
    a=p.parse_args(); result=run(a.reviewer.resolve()); result=json.dumps(result,indent=2,allow_nan=False)
    if a.output:
        with a.output.open("x",encoding="utf-8") as f:f.write(result+"\n")
    print(result)
