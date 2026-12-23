"""Local crossover study state, blinded scoring and paired analysis. Standard library only."""
import csv
from contextlib import contextmanager
from functools import wraps
import hashlib
import json
from pathlib import Path
import random
import re
import secrets
import sqlite3
from statistics import mean, median

CAP = 720.0
BREAK = 120.0
KINDS = ("valid", "fault", "scope")
SEQUENCES = ((("A","usual"),("B","reviewer")), (("A","reviewer"),("B","usual")),
             (("B","usual"),("A","reviewer")), (("B","reviewer"),("A","usual")))
ANSWERS = ("accepted","inconsistent","indeterminate")
PUBLIC = ("source","solution","reference")
def encoded(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8")

def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()

def validate_forms(forms):
    tasks = forms["tasks"]
    if len(tasks)!=6 or {(t["pack"],t["kind"]) for t in tasks}!={(p,k) for p in ("A","B") for k in KINDS}:
        raise ValueError("Require exactly one of each task kind in each pack")
    if len({t["id"] for t in tasks})!=6:
        raise ValueError("Task IDs must be unique")
    if len({digest(t["source"]) for t in tasks})!=6:
        raise ValueError("Use six distinct source cases")
    for t in tasks:
        if any(not isinstance(t.get(k),dict) for k in PUBLIC) or t["profile"] not in ("basic","qlim"):
            raise ValueError("Missing source, state, reference or profile")
        if t["key"].get("decision")!={"valid":"accepted","fault":"inconsistent","scope":"indeterminate"}[t["kind"]] or not t["key"].get("criterion"):
            raise ValueError("Each task needs a compatible verdict and required physical evidence")
    train = forms["orientation"]
    if any(not isinstance(train.get(k),dict) for k in PUBLIC) or not train.get("explanation") or train.get("profile") not in ("basic","qlim"):
        raise ValueError("Missing common orientation exercise")
    if digest(train["source"]) in {digest(t["source"]) for t in tasks}:
        raise ValueError("Orientation source must be distinct from every measured source")

def reviewer_fingerprint(script):
    root=script.resolve().parents[1]
    files=[script.resolve(),root/"audit.py",root/"regulation_audit"/"check.py"]
    files.extend(p for p in sorted(script.resolve().parent.glob("*.py"))
                 if p.resolve()!=script.resolve() and not p.name.startswith("test"))
    entries={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    return digest(entries)

def initialize(path, forms, kind, reviewer, seed=None):
    if kind not in ("rehearsal","human"): raise ValueError("Invalid study mode")
    if kind=="human" and forms.get("purpose")!="private-human-study":
        raise ValueError("Real sessions require separately curated, undisclosed human-study inputs")
    validate_forms(forms)
    if kind=="human":
        from rehearsal_forms import forms as rehearsal_forms
        public_sources={digest(t["source"]) for t in rehearsal_forms()["tasks"]}
        if public_sources.intersection(digest(t["source"]) for t in forms["tasks"]):
            raise ValueError("Public rehearsal circuits cannot be used for collection")
    if path.exists(): raise FileExistsError(path)
    seed=secrets.randbits(128) if seed is None else seed
    rng=random.Random(seed)
    by={(t["pack"],t["kind"]):t["id"] for t in forms["tasks"]}
    reviewer_hash=reviewer_fingerprint(reviewer)
    slots=[(s,r) for s in range(4) for r in range(3)]
    rng.shuffle(slots)
    private=path.open("xb");private.close()
    try:
        with open_db(path) as db:
            db.executescript("""
            CREATE TABLE study (mode TEXT, seed TEXT, forms TEXT, forms_hash TEXT, reviewer_hash TEXT, close_note TEXT, score_lock INTEGER DEFAULT 0);
            CREATE TABLE people (code TEXT PRIMARY KEY, seq INTEGER, rotation INTEGER, eligible INTEGER,
                experience TEXT, trained INTEGER DEFAULT 0, withdrew INTEGER DEFAULT 0, break_until REAL DEFAULT 0);
            CREATE TABLE screenouts (code TEXT PRIMARY KEY,experience TEXT NOT NULL);
            CREATE TABLE trials (code TEXT, pos INTEGER, period INTEGER, task TEXT, arm TEXT,
                score_id TEXT UNIQUE, state TEXT DEFAULT 'pending', started REAL, elapsed REAL,
                response TEXT, evidence TEXT, assisted INTEGER DEFAULT 0, grade INTEGER, PRIMARY KEY(code,pos));
            CREATE TABLE locking (code TEXT PRIMARY KEY, owner TEXT NOT NULL);
            """)
            db.execute("INSERT INTO study(mode,seed,forms,forms_hash,reviewer_hash) VALUES (?,?,?,?,?)",(kind,str(seed),encoded(forms).decode(),digest(forms),reviewer_hash))
            for i,(seq,rot) in enumerate(slots,1):
                code=f"P{i:02d}"
                db.execute("INSERT INTO people(code,seq,rotation) VALUES(?,?,?)",(code,seq+1,rot))
                for b,(pack,arm) in enumerate(SEQUENCES[seq],1):
                    for j in range(3):
                        k=KINDS[(j+rot+b-1)%3];pos=(b-1)*3+j+1
                        db.execute("INSERT INTO trials(code,pos,period,task,arm,score_id) VALUES(?,?,?,?,?,?)",
                                   (code,pos,b,by[pack,k],arm,secrets.token_hex(12)))
            db.commit()
    except Exception:
        path.unlink(missing_ok=True);raise
    return {"mode":kind,"participants_allocated":12,"trial_slots":72,"forms_sha256":digest(forms),"reviewer_sha256":reviewer_hash}

@contextmanager
def open_db(path):
    # SQLite URI mode=rw prevents a typo creating an empty study.
    db=sqlite3.connect(path.resolve().as_uri()+"?mode=rw",uri=True,timeout=10)
    db.row_factory=sqlite3.Row
    try:
        with db: yield db
    finally:
        db.close()

def atomic_admin(action):
    @wraps(action)
    def update(db,*args,**kwargs):
        with db:
            db.execute("BEGIN IMMEDIATE")
            return action(db,*args,**kwargs)
    return update

@atomic_admin
def enroll(db,code,experience,eligible):
    if db.execute("SELECT close_note FROM study").fetchone()[0] is not None: raise ValueError("Cohort already closed")
    if not experience.strip() or len(experience)>250: raise ValueError("Record prior experience in 1–250 characters")
    if not eligible:
        if not re.fullmatch(r"E[0-9]{2,6}",code):raise ValueError("Use a separate screening code such as E01 for a person screened out before randomization")
        db.execute("CREATE TABLE IF NOT EXISTS screenouts (code TEXT PRIMARY KEY,experience TEXT NOT NULL)")
        if db.execute("SELECT 1 FROM screenouts WHERE code=?",(code,)).fetchone():raise ValueError("Screening code already recorded")
        db.execute("INSERT INTO screenouts VALUES(?,?)",(code,experience.strip()))
        return
    if db.execute("SELECT mode FROM study").fetchone()[0]=="human":
        next_code=db.execute("SELECT code FROM people WHERE eligible IS NULL ORDER BY code LIMIT 1").fetchone()
        if next_code is None or code!=next_code[0]:raise ValueError("Enroll eligible participants in chronological slot order, P01 through P12")
    cur=db.execute("UPDATE people SET eligible=?, experience=? WHERE code=? AND eligible IS NULL",(int(eligible),experience.strip(),code))
    if cur.rowcount!=1: raise ValueError("Unknown or already assessed participant")
    db.commit()

def end_active(db,code,now,reason):
    row=db.execute("SELECT pos,started FROM trials WHERE code=? AND state='active'",(code,)).fetchone()
    if row is None:return
    expired=now-row["started"]>=CAP
    db.execute("UPDATE trials SET state=?,elapsed=? WHERE code=? AND pos=? AND state='active'",
               ("timeout" if expired else reason,CAP if expired else None,code,row["pos"]))
    if row["pos"]==3:db.execute("UPDATE people SET break_until=? WHERE code=?",(now+BREAK,code))

@atomic_admin
def withdraw_participant(db,code,session=None):
    if db.execute("SELECT close_note FROM study").fetchone()[0] is not None:
        raise ValueError("Collection already closed")
    if session is not None:
        session.owns()
        end_active(db,code,session.now(),"withdrawn")
    elif db.execute("SELECT 1 FROM trials WHERE code=? AND state='active'",(code,)).fetchone():
        raise ValueError("Use the live session withdrawal button. For a crashed server recover the interrupted session first.")
    changed=db.execute("UPDATE people SET withdrew=1 WHERE code=? AND eligible=1 AND withdrew=0",(code,))
    if changed.rowcount!=1:raise ValueError("Eligible enrolled participant required")
    db.execute("UPDATE trials SET state='withdrawn' WHERE code=? AND state IN ('active','pending')",(code,))
    db.execute("DELETE FROM locking WHERE code=?",(code,))
    db.commit()

class Session:
    def __init__(self,db,code,now,recover=False):
        self.db,self.code,self.now=db,code,now
        self.owner=secrets.token_hex(16)
        db.execute("BEGIN IMMEDIATE")
        try:
            row=db.execute("SELECT * FROM people WHERE code=?",(code,)).fetchone()
            if db.execute("SELECT close_note FROM study").fetchone()[0] is not None:raise ValueError("Cohort already closed")
            if not row or row["eligible"]!=1 or row["withdrew"]:raise ValueError("Eligible enrolled participant required")
            prev=db.execute("SELECT owner FROM locking WHERE code=?",(code,)).fetchone()
            if prev and not recover: raise ValueError("A session already owns this participant; explicit administrator recovery required")
            if prev:
                db.execute("UPDATE trials SET state='interrupted' WHERE code=? AND state='active'",(code,))
                db.execute("DELETE FROM locking WHERE code=?",(code,))
                # A restarted machine may have a different monotonic-clock epoch.
                # Require the entire inter-block break again if it was in progress.
            if db.execute("SELECT state FROM trials WHERE code=? AND pos=3",(code,)).fetchone()[0]=="interrupted":
                db.execute("UPDATE people SET break_until=1 WHERE code=? AND EXISTS (SELECT 1 FROM trials WHERE code=? AND pos=4 AND state='pending')",(code,code))
            db.execute("UPDATE people SET break_until=? WHERE code=? AND break_until>0",(now()+BREAK,code))
            db.execute("INSERT INTO locking VALUES(?,?)",(code,self.owner)); db.commit()
        except Exception:
            db.rollback();raise
        self.forms=json.loads(db.execute("SELECT forms FROM study").fetchone()[0])
        self.tasks={t["id"]:t for t in self.forms["tasks"]}

    def owns(self):
        r=self.db.execute("SELECT owner FROM locking WHERE code=?",(self.code,)).fetchone()
        if not r or r[0]!=self.owner:raise ValueError("Session ownership changed")

    def close(self):
        self.db.execute("BEGIN IMMEDIATE")
        current=self.db.execute("SELECT owner FROM locking WHERE code=?",(self.code,)).fetchone()
        if not current or current[0]!=self.owner:
            self.db.rollback()
            return
        end_active(self.db,self.code,self.now(),"interrupted")
        self.db.execute("DELETE FROM locking WHERE code=?",(self.code,));self.db.commit()

    def head(self):
        self.owns()
        return self.db.execute("SELECT * FROM trials WHERE code=? AND state IN ('pending','active') ORDER BY pos LIMIT 1",(self.code,)).fetchone()

    def _complete(self,row,how,elapsed,response=None,evidence=None,assisted=False):
        cur=self.db.execute("UPDATE trials SET state=?,elapsed=?,response=?,evidence=?,assisted=? WHERE code=? AND pos=? AND state='active'",
                     (how,elapsed,response,evidence,int(assisted),self.code,row["pos"]))
        if cur.rowcount!=1:raise ValueError("Trial already closed")
        if row["pos"]==3:self.db.execute("UPDATE people SET break_until=? WHERE code=?",(self.now()+BREAK,self.code))
        self.db.commit()

    def state(self):
        row=self.head()
        person=self.db.execute("SELECT * FROM people WHERE code=?",(self.code,)).fetchone()
        if person["withdrew"] or not row:return {"state":"done"}
        if not person["trained"]:return {"state":"orientation"}
        if row["state"]=="active":
            elapsed=max(0,self.now()-row["started"])
            if elapsed>=CAP:
                self._complete(row,"timeout",CAP)
                return self.state()
            return {"state":"active","slot":row["pos"],"remaining_s":CAP-elapsed,"arm":row["arm"],
                    "profile":self.tasks[row["task"]]["profile"]}
        if row["pos"]==4 and person["break_until"]>self.now():
            return {"state":"break","remaining_s":person["break_until"]-self.now()}
        return {"state":"ready","slot":row["pos"],"arm":row["arm"]}

    def train(self):
        if self.state()["state"]!="orientation":raise ValueError("Orientation already recorded")
        self.db.execute("UPDATE people SET trained=1 WHERE code=?",(self.code,));self.db.commit()

    def start(self,slot):
        view=self.state()
        if view["state"]!="ready" or slot!=view["slot"]:raise ValueError("Trial cannot start")
        self.db.execute("UPDATE trials SET state='active',started=? WHERE code=? AND pos=? AND state='pending'",(self.now(),self.code,slot))
        if slot==4:self.db.execute("UPDATE people SET break_until=0 WHERE code=?",(self.code,))
        self.db.commit()
        return self.state()

    def submit(self,slot,response,evidence,assisted=False):
        view=self.state()
        if view["state"]!="active" or slot!=view["slot"]:raise ValueError("Response window closed")
        if response not in ANSWERS or not isinstance(evidence,str) or not 1<=len(evidence.strip())<=3000:
            raise ValueError("Provide a verdict and 1–3000 characters of evidence")
        row=self.head()
        elapsed=self.now()-row["started"]
        if elapsed>=CAP:
            self._complete(row,"timeout",CAP);raise ValueError("Time expired")
        self._complete(row,"submitted",max(0,elapsed),response,evidence.strip(),assisted)
        return self.state()

    def withdraw(self):
        self.owns()
        withdraw_participant(self.db,self.code,self)

    def material(self,slot):
        view=self.state()
        if view["state"]!="active" or view["slot"]!=slot:raise ValueError("Task no longer visible")
        row=self.head()
        return self.tasks[row["task"]],row["arm"]

def write_scoring(db,path):
    if db.execute("SELECT close_note FROM study").fetchone()[0] is None:raise ValueError("Close collection before exporting scoring materials")
    rows=db.execute("SELECT score_id,task,response,evidence FROM trials WHERE state='submitted' ORDER BY score_id").fetchall()
    forms=json.loads(db.execute("SELECT forms FROM study").fetchone()[0])
    keys={t["id"]:t["key"] for t in forms["tasks"]}
    with path.open("x",newline="",encoding="utf-8") as f:
        w=csv.writer(f);w.writerow(("score_id","answer","rationale","expected_verdict","evidence_criterion","evidence_met"))
        for r in rows:
            key=keys[r["task"]];w.writerow((r["score_id"],r["response"],r["evidence"],key["decision"],key["criterion"],""))
    return len(rows)

@atomic_admin
def import_scoring(db,path):
    # One complete, atomic scoring lock. Fail closed on missing, additional or repeated IDs.
    meta=db.execute("SELECT close_note,score_lock FROM study").fetchone()
    if meta[0] is None or meta[1]:raise ValueError("Collection must be closed and grading still open")
    with path.open(encoding="utf-8-sig",newline="") as f:data=list(csv.DictReader(f))
    rows={r["score_id"]:r for r in db.execute("SELECT * FROM trials WHERE state='submitted'")}
    forms=json.loads(db.execute("SELECT forms FROM study").fetchone()[0])
    keys={t["id"]:t["key"] for t in forms["tasks"]}
    if len(data)!=len(rows) or {r["score_id"] for r in data}!=set(rows) or any(r["grade"] is not None for r in rows.values()):
        raise ValueError("Incomplete/duplicate score IDs or scores already locked")
    checked=[]
    for r in data:
        flag=r["evidence_met"]
        if flag not in ("0","1"):raise ValueError("Every evidence mark must be 0 or 1")
        orig=rows[r["score_id"]]
        key=keys[orig["task"]]
        if (r["answer"],r["rationale"],r["expected_verdict"],r["evidence_criterion"])!=(orig["response"],orig["evidence"],key["decision"],key["criterion"]):
            raise ValueError("Only change the evidence_met column")
        correct=(flag=="1" and orig["response"]==key["decision"])
        checked.append((int(correct),r["score_id"]))
    db.executemany("UPDATE trials SET grade=? WHERE score_id=?",checked)
    db.execute("UPDATE study SET score_lock=1");db.commit()
    return len(checked)

@atomic_admin
def close_cohort(db,note):
    if not note.strip():raise ValueError("Record the reason collection ended")
    if db.execute("SELECT 1 FROM locking LIMIT 1").fetchone():raise ValueError("Close participant servers first")
    if db.execute("SELECT 1 FROM trials t JOIN people p ON p.code=t.code WHERE p.eligible=1 AND t.state IN ('active','pending') LIMIT 1").fetchone():
        raise ValueError("Finish or explicitly withdraw remaining enrolled participants")
    changed=db.execute("UPDATE study SET close_note=? WHERE close_note IS NULL",(note.strip(),))
    if not changed.rowcount:raise ValueError("Cohort already closed")
    db.commit()

def analyze(db):
    mode,fh,rh,close,locked=db.execute("SELECT mode,forms_hash,reviewer_hash,close_note,score_lock FROM study").fetchone()
    if mode=="human" and not locked:raise ValueError("Close collection and lock blinded grading before viewing participant results")
    forms=json.loads(db.execute("SELECT forms FROM study").fetchone()[0])
    packs={t["id"]:t["pack"] for t in forms["tasks"]}
    cases=[dict(r) for r in db.execute("SELECT * FROM trials ORDER BY code,pos")]
    people=[dict(r) for r in db.execute("SELECT * FROM people ORDER BY code")]
    by={};counts={};strata={};period1={};times=[]
    for r in cases:
        status=r["state"];counts[status]=counts.get(status,0)+1
        arm=r["arm"];complete=status=="timeout" or (status=="submitted" and r["grade"] is not None)
        correct=bool(status=="submitted" and r["grade"] and not r["assisted"])
        score=r["elapsed"] if correct else CAP
        if complete:
            by.setdefault(r["code"],{}).setdefault(arm,[]).append(score)
            for key in (arm,f"{arm}/pack-{packs[r['task']]}",f"{arm}/period-{r['period']}"):
                bucket=strata.setdefault(key,{"scored":0,"correct_unassisted":0,"assisted":0,"timeouts":0})
                bucket["scored"]+=1;bucket["correct_unassisted"]+=int(correct);bucket["assisted"]+=r["assisted"];bucket["timeouts"]+=int(status=="timeout")
            if r["period"]==1:period1.setdefault((r["code"],arm),[]).append(score)
        times.append({"participant":r["code"],"slot":r["pos"],"arm":arm,"period":r["period"],"pack":packs[r["task"]],
                      "status":status,"elapsed_s":r["elapsed"],"grade":r["grade"],"assisted":bool(r["assisted"]),
                      "capped_score_s":score if complete else None})
    diffs=[]
    for p in people:
        d=by.get(p["code"],{})
        if len(d.get("usual",[]))==len(d.get("reviewer",[]))==3:
            diffs.append({"participant":p["code"],"reviewer_minus_usual_s":mean(d["reviewer"])-mean(d["usual"])})
    first={arm:[mean(vals) for (_,a),vals in period1.items() if a==arm and len(vals)==3] for arm in ("usual","reviewer")}
    screenouts=0
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='screenouts'").fetchone():
        screenouts=db.execute("SELECT COUNT(*) FROM screenouts").fetchone()[0]
    return {"mode":mode,"forms_sha256":fh,"reviewer_sha256":rh,"collection_close_note":close,"scores_locked":bool(locked),
            "participants_planned":12,"participants_eligible":sum(p["eligible"]==1 for p in people),
            "participants_not_assessed":sum(p["eligible"] is None for p in people),"participants_ineligible":screenouts+sum(p["eligible"]==0 for p in people),
            "withdrawals":sum(p["withdrew"] for p in people),"state_counts":counts,"strata":strata,"paired":diffs,
            "median_paired_difference_s":median(r["reviewer_minus_usual_s"] for r in diffs) if diffs else None,
            "first_period_mean_of_each_complete_participant_s":first,"rows":times}
