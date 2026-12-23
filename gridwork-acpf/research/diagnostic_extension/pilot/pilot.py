"""Run and administer the offline PowerGrid crossover pilot. No external services."""
import argparse
import html
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.parse import parse_qs, urlsplit

from study import ANSWERS, Session, analyze, close_cohort, enroll, import_scoring, initialize, open_db, reviewer_fingerprint, withdraw_participant, write_scoring

def page(title,body,refresh=None):
    meta=f'<meta http-equiv="refresh" content="{max(1,int(refresh)+1)}">' if refresh is not None else ""
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{meta}'
        '<style>body{max-width:780px;margin:3rem auto;padding:0 1rem;font:17px/1.55 system-ui,sans-serif;color:#183039}'
        'a{color:#00645e}label,textarea,select{display:block}textarea{width:96%;height:8rem}'
        'button,select,textarea{font:inherit;padding:.45rem;margin:.45rem 0}button{cursor:pointer}pre{overflow:auto;max-height:65vh;background:#edf4f2;padding:1rem;font-size:13px}</style>'
        f'<title>{html.escape(title)}</title><main><h1>{html.escape(title)}</h1>{body}</main></html>').encode("utf-8")

def review(task,script):
    with TemporaryDirectory() as temp:
        wd=Path(temp)
        for k in ("source","solution","reference"):
            (wd/(k+".json")).write_text(json.dumps(task[k],allow_nan=False),encoding="utf-8")
        cp=subprocess.run([sys.executable,str(script),"one",str(wd/"source.json"),str(wd/"solution.json"),
                           "--reference",str(wd/"reference.json"),"--profile",task["profile"]],capture_output=True,timeout=30,check=False)
        if cp.returncode not in (0,2,3):raise ValueError("Reviewer failed; record the environment failure")
        return json.loads(cp.stdout)

def controls(s,slot=None):
    n=f'<input type="hidden" name="slot" value="{slot}">' if slot is not None else ''
    return f'<form method="post" action="/{s}">{n}'

def links(slot):
    return ' · '.join(f'<a href="/{slot}/{name}.json" download="{name}.json">{name}.json</a>' for name in ("source","solution","reference"))

def serve(db,code,script,port,recover=False,on_ready=None):
    if reviewer_fingerprint(script)!=db.execute("SELECT reviewer_hash FROM study").fetchone()[0]:
        raise ValueError("Reviewer code differs from the study initialization")
    session=Session(db,code,time.monotonic,recover)
    host=None
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def send(self,status,raw,typ="text/html; charset=utf-8"):
            self.send_response(status);self.send_header("Content-Type",typ);self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
        def redirect(self):
            self.send_response(303);self.send_header("Location","/");self.end_headers()
        def allowed(self):
            return self.headers.get("Host")==host
        def do_GET(self):
            if not self.allowed():return self.send(403,b"Loopback host required","text/plain")
            try:
                if self.path=="/withdraw":
                    return self.send(200,page("Withdraw from the study","<p>This ends your session. Previously submitted responses are retained under this protocol.</p>"+controls("withdraw")+"<button>Confirm withdrawal</button></form><p><a href='/'>Continue session</a></p>"))
                parts=urlsplit(self.path).path.strip("/").split("/")
                if parts!=[""]:
                    if len(parts)!=2:raise ValueError("Unknown path")
                    ident,kind=parts
                    if ident=="training" and session.state()["state"]=="orientation":
                        task,arm=session.forms["orientation"],"reviewer"
                    else:
                        task,arm=session.material(int(ident))
                    if kind in ("source.json","solution.json","reference.json"):
                        return self.send(200,json.dumps(task[kind[:-5]],allow_nan=False).encode(),"application/json")
                    if kind=="review" and arm=="reviewer":
                        return self.send(200,page("Source review","<pre>"+html.escape(json.dumps(review(task,script),indent=2))+"</pre>"))
                    return self.send(404,b"Unavailable","text/plain")
                view=session.state(); status=view["state"]
                if status=="orientation":
                    note=html.escape(session.forms["orientation"]["explanation"])
                    return self.send(200,page("Common orientation",f"<p>{note}</p><p>{links('training')} · <a href='/training/review' target='_blank'>Practice reviewer</a></p>"+controls("train")+"<button>Finish orientation</button></form>"))
                if status=="break":
                    return self.send(200,page("Between blocks","<p>Take the fixed two-minute break. No scores are shown between tasks.</p>",view["remaining_s"]))
                if status=="done":return self.send(200,page("Session closed","<p>Your recorded responses are with the study administrator.</p>"))
                slot=view["slot"];arm=view["arm"]
                label="usual review tools" if arm=="usual" else "usual tools plus the source reviewer"
                if status=="ready":
                    return self.send(200,page(f"Task {slot} of 6",f"<p>Use {label}. The 12-minute clock starts when you open this task.</p>"+controls("start",slot)+"<button>Open task</button></form>"))
                aids=f" · <a href='/{slot}/review' target='_blank'>Run source reviewer</a>" if arm=="reviewer" else ""
                options="".join(f'<option value="{v}">{v}</option>' for v in ANSWERS)
                content=(f"<p>Review the submitted {html.escape(view['profile'])} candidate under the original source. You may use {label}.</p>"
                  f"<p>{links(slot)}{aids}</p><p>Give a verdict and its supporting physical evidence. If a reported field is wrong, identify the original bus or branch end, quantity and units. If evidence is missing, name it.</p>"
                  f"<p>Time remaining when this page loaded: {int(view['remaining_s'])} seconds.</p>"+controls("answer",slot)
                  +f'<label>Verdict<select required name="verdict"><option value="">Select a verdict</option>{options}</select></label>'
                   '<label>Evidence<textarea required maxlength="3000" name="evidence"></textarea></label>'
                   '<label><input type="checkbox" name="assisted" value="yes"> I received help on this task</label>'
                   '<button>Submit first final answer</button></form>')
                return self.send(200,page(f"Task {slot} of 6",content+"<p><a href='/withdraw'>Withdraw from study</a></p>"))
            except (ValueError,KeyError,subprocess.SubprocessError) as e:return self.send(409,page("Unavailable",html.escape(str(e))+' <a href="/">Return to session</a>'))
        def do_POST(self):
            if not self.allowed() or self.headers.get("Origin") not in (None,"http://"+host):return self.send(403,b"Origin mismatch","text/plain")
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<=n<=20000:raise ValueError("Invalid request size")
                data=parse_qs(self.rfile.read(n).decode())
                if self.path=="/train":session.train()
                elif self.path=="/withdraw":
                    session.withdraw()
                    return self.send(200,page("Withdrawal recorded","<p>Your session has ended.</p>"))
                elif self.path=="/start":session.start(int(data["slot"][0]))
                elif self.path=="/answer":
                    session.submit(int(data["slot"][0]),data["verdict"][0],data["evidence"][0],data.get("assisted")==["yes"])
                else: return self.send(404,b"Unknown action","text/plain")
                self.redirect()
            except (IndexError,ValueError,KeyError,UnicodeError) as e:return self.send(409,page("Request not recorded",html.escape(str(e))+' <a href="/">Return to session</a>'))
    class ParticipantServer(HTTPServer):
        def service_actions(self):
            # Enforce a live deadline even when the participant closes the page.
            owner=db.execute("SELECT owner FROM locking WHERE code=?",(code,)).fetchone()
            if owner and owner[0]==session.owner:session.state()

    try:
        with ParticipantServer(("127.0.0.1",port),Handler) as http:
            host=f"127.0.0.1:{http.server_port}"
            print(f"Participant session http://{host}",flush=True)
            if on_ready:on_ready(http)
            http.serve_forever()
    finally:session.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    actions=p.add_subparsers(dest="action",required=True)
    init=actions.add_parser("init"); init.add_argument("db",type=Path)
    mode=init.add_mutually_exclusive_group(required=True);mode.add_argument("--rehearsal",action="store_true");mode.add_argument("--private-forms",type=Path)
    init.add_argument("--seed",type=int);init.add_argument("--reviewer",type=Path,required=True)
    for act in ("enroll","serve","withdraw","close","scoring-export","score-lock","analyze"):
        cmd=actions.add_parser(act);cmd.add_argument("db",type=Path)
        if act in ("serve","withdraw","enroll"):cmd.add_argument("participant")
        if act=="serve":
            cmd.add_argument("--reviewer",type=Path,required=True);cmd.add_argument("--port",type=int,default=0);cmd.add_argument("--recover",action="store_true")
        if act=="enroll":cmd.add_argument("--experience",required=True);cmd.add_argument("--ineligible",action="store_true")
        if act=="close":cmd.add_argument("--note",required=True)
        if act in ("scoring-export","score-lock","analyze"):cmd.add_argument("file",type=Path)
    a=p.parse_args()
    if a.action=="init":
        if a.rehearsal:
            from rehearsal_forms import forms
            data=forms()
        else:data=json.loads(a.private_forms.read_bytes())
        print(json.dumps(initialize(a.db,data,"rehearsal" if a.rehearsal else "human",a.reviewer,a.seed),indent=2));return
    with open_db(a.db) as db:
        if a.action=="enroll":enroll(db,a.participant,a.experience,not a.ineligible)
        elif a.action=="serve":
            if not a.reviewer.is_file():raise ValueError("Provide the executable reviewer Python script")
            try:serve(db,a.participant,a.reviewer.resolve(),a.port,a.recover)
            except KeyboardInterrupt:pass
        elif a.action=="withdraw":withdraw_participant(db,a.participant)
        elif a.action=="close":close_cohort(db,a.note)
        elif a.action=="scoring-export":print(write_scoring(db,a.file))
        elif a.action=="score-lock":print(import_scoring(db,a.file))
        elif a.action=="analyze":
            report=analyze(db)
            with a.file.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=="__main__":
    try:main()
    except (ValueError,FileExistsError) as err:raise SystemExit(str(err))
