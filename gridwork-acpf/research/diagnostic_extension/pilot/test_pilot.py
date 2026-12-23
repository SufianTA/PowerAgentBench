import csv
import json
import os
from pathlib import Path
from queue import Queue
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from pilot import serve
from rehearse import Clock, run
from rehearsal_forms import construct_forms, forms
from study import BREAK, CAP, KINDS, Session, analyze, close_cohort, enroll, import_scoring, initialize, open_db, withdraw_participant, write_scoring

REVIEWER=Path(os.environ["POWERGRID_PILOT_REVIEWER"]).resolve()

class PilotTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.dir=Path(self.tmp.name);self.path=self.dir/"study.sqlite"
        initialize(self.path,forms(),"rehearsal",REVIEWER,82)
        self.ctx=open_db(self.path);self.db=self.ctx.__enter__()
        self.addCleanup(self.ctx.__exit__,None,None,None)
        self.clock=Clock()

    def session(self,code="P01"):
        enroll(self.db,code,"Experienced, no prior reviewer",True)
        s=Session(self.db,code,self.clock);s.train();return s

    def test_allocation_balanced_and_first_period(self):
        self.assertEqual(dict(self.db.execute("SELECT seq,count(*) FROM people GROUP BY seq")),{1:3,2:3,3:3,4:3})
        tasks={t["id"]:t for t in forms()["tasks"]}
        for seq in range(1,5):
            for period in (1,2):
                for ordinal in range(1,4):
                    pos=(period-1)*3+ordinal
                    kinds=[tasks[r[0]]["kind"] for r in self.db.execute("SELECT t.task FROM trials t JOIN people p ON p.code=t.code WHERE seq=? AND pos=?",(seq,pos))]
                    self.assertEqual(set(kinds),set(KINDS))
        for (code,) in self.db.execute("SELECT code FROM people"):
            rows=list(self.db.execute("SELECT task,arm FROM trials WHERE code=?",(code,)))
            self.assertEqual(len({r[0] for r in rows}),6)
            self.assertEqual(sum(r[1]=="reviewer" for r in rows),3)
        with self.assertRaises(ValueError):initialize(self.dir/"real.db",forms(),"human",REVIEWER,82)
        public=forms();public["purpose"]="private-human-study"
        with self.assertRaisesRegex(ValueError,"Public rehearsal"):initialize(self.dir/"real.db",public,"human",REVIEWER)

    def test_admin_withdraw_preserves_active_disposition(self):
        s=self.session();s.start(1);s.submit(1,"accepted","historical response")
        s.start(2)
        with open_db(self.path) as admin:
            with self.assertRaisesRegex(ValueError,"live session"):withdraw_participant(admin,"P01")
        s.withdraw()
        s.close()
        status=[r[0] for r in self.db.execute("SELECT state FROM trials WHERE code='P01' ORDER BY pos")]
        self.assertEqual(status,["submitted"]+["withdrawn"]*5)
        with self.assertRaises(ValueError):s.submit(2,"accepted","late")

    def test_expired_unobserved_deadline_at_close_and_withdrawal(self):
        for code,elapsed,action,expected in (("P01",721,"close","timeout"),("P02",720,"withdraw","timeout"),
                                             ("P03",719,"close","interrupted"),("P04",719,"withdraw","withdrawn")):
            s=self.session(code);s.start(1);self.clock.step(elapsed);getattr(s,action)()
            result=self.db.execute("SELECT state,elapsed FROM trials WHERE code=? AND pos=1",(code,)).fetchone()
            self.assertEqual(tuple(result),(expected,CAP if expected=="timeout" else None))

    def test_orientation_overlap_rejected(self):
        demo=forms()
        demo["orientation"].update({k:demo["tasks"][0][k] for k in ("source","reference","solution")})
        with self.assertRaisesRegex(ValueError,"Orientation source"):
            initialize(self.dir/"repeat.sqlite",demo,"rehearsal",REVIEWER,3)

    def test_sealed_forms_against_independent_circuit_construction(self):
        def compare(a,b):
            if isinstance(a,dict):
                self.assertEqual(a.keys(),b.keys())
                for k in a:compare(a[k],b[k])
            elif isinstance(a,list):
                self.assertEqual(len(a),len(b))
                for x,y in zip(a,b):compare(x,y)
            elif isinstance(a,float):self.assertAlmostEqual(a,b,delta=1e-10)
            else:self.assertEqual(a,b)
        compare(construct_forms(),forms())

    def test_human_scoring_embargo(self):
        self.db.execute("UPDATE study SET mode='human'");self.db.commit()
        with self.assertRaisesRegex(ValueError,"lock blinded grading"):analyze(self.db)
        close_cohort(self.db,"No enrollment")
        scorefile=self.dir/"empty.csv";write_scoring(self.db,scorefile);import_scoring(self.db,scorefile)
        self.assertIsNone(analyze(self.db)["median_paired_difference_s"])

    def test_screened_out_people_do_not_consume_randomized_slots(self):
        self.db.execute("UPDATE study SET mode='human'");self.db.commit()
        enroll(self.db,"E01","Saw the cases previously",False)
        with self.assertRaisesRegex(ValueError,"already recorded"):enroll(self.db,"E01","repeat",False)
        with self.assertRaisesRegex(ValueError,"chronological"):enroll(self.db,"P02","first eligible",True)
        for i in range(1,13):
            code=f"P{i:02d}"
            enroll(self.db,code,"eligible",True)
            withdraw_participant(self.db,code)
        close_cohort(self.db,"Simulated withdrawals")
        scoring=self.dir/"screening.csv";write_scoring(self.db,scoring);import_scoring(self.db,scoring)
        report=analyze(self.db)
        self.assertEqual((report["participants_ineligible"],report["participants_eligible"],report["withdrawals"]),(1,12,12))

    def test_first_answer_and_deadline(self):
        s=self.session();s.start(1);self.clock.step(2)
        s.submit(1,"accepted","Original report",False)
        with self.assertRaises(ValueError):s.submit(1,"inconsistent","Revised",False)
        s.start(2);self.clock.step(CAP)
        with self.assertRaises(ValueError):s.submit(2,"accepted","Late",False)
        s.start(3);s.submit(3,"indeterminate","Active unsupported input")
        self.assertEqual(s.state()["state"],"break")
        with self.assertRaises(ValueError):s.start(4)
        self.clock.step(BREAK);s.start(4)
        s.withdraw();s.close()
        summary=analyze(self.db)
        self.assertEqual(summary["withdrawals"],1)
        self.assertEqual(summary["state_counts"]["timeout"],1)
        self.assertIsNone(summary["median_paired_difference_s"])
        self.assertEqual(self.db.execute("SELECT evidence FROM trials WHERE code='P01' AND pos=1").fetchone()[0],"Original report")

    def test_recovery_preserves_interrupted_and_no_grade(self):
        s=self.session();s.start(1)
        with self.assertRaises(ValueError):Session(self.db,"P01",self.clock)
        r=Session(self.db,"P01",self.clock,recover=True)
        self.assertEqual(r.state()["slot"],2)
        with self.assertRaises(ValueError):s.submit(1,"accepted","late")
        r.withdraw();r.close()
        rows=analyze(self.db)["rows"];self.assertEqual(rows[0]["status"],"interrupted");self.assertIsNone(rows[0]["capped_score_s"])

    def test_blinded_grading_atomic_and_historical(self):
        s=self.session();s.start(1);s.submit(1,"accepted","first sealed evidence");s.withdraw();s.close()
        f=self.dir/"marks.csv"
        with self.assertRaises(ValueError):write_scoring(self.db,f)
        close_cohort(self.db,"Early close, withdrawal documented")
        write_scoring(self.db,f)
        with f.open(newline="",encoding="utf-8") as stream:rows=list(csv.DictReader(stream))
        for k in ("participant","period","arm","elapsed"):self.assertNotIn(k,rows[0])
        for val in ("","x","1"):
            rows[0]["evidence_met"]=val
            orig=rows[0]["rationale"]
            if val=="1":rows[0]["rationale"]="modified"
            with f.open("w",newline="",encoding="utf-8") as stream:
                wr=csv.DictWriter(stream,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
            with self.assertRaises(ValueError):import_scoring(self.db,f)
            rows[0]["rationale"]=orig
        with f.open("w",newline="",encoding="utf-8") as stream:
            wr=csv.DictWriter(stream,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
        self.assertEqual(import_scoring(self.db,f),1)
        with self.assertRaises(ValueError):import_scoring(self.db,f)
        self.assertTrue(analyze(self.db)["scores_locked"])

    def test_real_loopback_browser_boundaries(self):
        self.check_browser(1)

    def test_real_loopback_treatment(self):
        self.check_browser(2)

    def check_browser(self,seq):
        code=self.db.execute("SELECT code FROM people WHERE seq=? LIMIT 1",(seq,)).fetchone()[0]
        enroll(self.db,code,"Rehearsal",True)
        ready=Queue()
        def runner():
            try:
                with open_db(self.path) as db:serve(db,code,REVIEWER,0,on_ready=ready.put)
            except Exception as exc:ready.put(exc)
        thr=threading.Thread(target=runner,daemon=True);thr.start()
        server=ready.get(timeout=12);self.assertFalse(isinstance(server,Exception),str(server))
        base=f"http://127.0.0.1:{server.server_port}"
        def request(path,data=None):
            cmd=Request(base+path,data=None if data is None else urlencode(data).encode())
            with urlopen(cmd,timeout=10) as rr:return rr.read()
        try:
            self.assertIn(b"Common orientation",request("/"))
            self.assertIn("bus",json.loads(request("/training/source.json")))
            with self.assertRaises(HTTPError):request("/1/source.json")
            request("/train",{});request("/start",{"slot":1})
            self.assertIn("bus",json.loads(request("/1/source.json")))
            if seq==1:
                with self.assertRaises(HTTPError):request("/1/review")
            else:
                self.assertIn(b"decision",request("/1/review"))
            with self.assertRaises(HTTPError):request("/2/source.json")
            with self.assertRaises(HTTPError):request("/1/key.json")
            request("/answer",{"slot":1,"verdict":"accepted","evidence":"Controlled test"})
            with self.assertRaises(HTTPError):request("/1/source.json")
            with self.assertRaises(HTTPError):request("/answer",{"slot":1,"verdict":"accepted","evidence":"Replacement"})
        finally:
            server.shutdown();thr.join(10)
        self.assertFalse(thr.is_alive())

    def test_complete_rehearsal(self):
        receipt=run(REVIEWER)
        self.assertEqual((receipt["human_participants"],receipt["trial_slots"],receipt["paired_records"],receipt["timeouts"],receipt["assisted"]),(0,72,12,1,1))
        self.assertEqual(receipt["incorrect_submitted"],1)

if __name__=="__main__":unittest.main()
