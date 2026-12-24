"""Give a frozen offline model each recorded usability packet in a separate context."""
from argparse import ArgumentParser
import hashlib
import json
import math
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen


def complete(messages):
    body = {"messages": messages, "temperature": 0, "seed": 5043, "max_tokens": 1400}
    request = Request("http://127.0.0.1:8188/v1/chat/completions",
                      data=json.dumps(body).encode(), headers={"Content-Type":"application/json"})
    with urlopen(request, timeout=600) as r:
        reply = json.load(r)
    return reply["choices"][0]["message"]["content"]


def calculator(requests):
    functions = {"hypot": math.hypot, "subtract": lambda a,b:a-b, "add": lambda a,b:a+b,
                 "multiply": lambda a,b:a*b, "max": max, "min": min}
    if not isinstance(requests, list) or len(requests)>64:
        raise ValueError("Expected a list of at most 64 calculations")
    answers = []
    for call in requests:
        if not isinstance(call,list) or len(call)!=3 or call[0] not in functions:
            raise ValueError("Expected [operator, number, number]")
        if not all(type(n) in (float,int) and math.isfinite(n) for n in call[1:]):
            raise ValueError("Calculator arguments must be finite numbers")
        answers.append(functions[call[0]](*call[1:]))
    return answers


def response_json(text):
    clean = text.strip()
    if clean.startswith("```"):
        clean = re.sub(r"^```(?:json)?\s*|\s*```$", "", clean, flags=re.I)
    return json.loads(clean)


def run(folder):
    for attempt in range(120):
        try:
            with urlopen("http://127.0.0.1:8188/health", timeout=3) as r:
                if r.status == 200:
                    break
        except OSError:
            time.sleep(1)
    out = {}
    for name in ("original-1","candidate-1","candidate-2","original-2"):
        packet = (folder / f"{name}.txt").read_text()
        messages = [{"role":"system","content":'Follow the packet. If you want a calculator, return '
            '{"calc":[["hypot",3,4],["subtract",10,4]]} with your own numbers. Supported operations '
            'are hypot, subtract, add, multiply, max, min. Otherwise give your final JSON array.'},
            {"role":"user","content":packet}]
        transcript = []
        for turn in range(4):
            reply = complete(messages)
            transcript.append({"reply":reply})
            try:
                v = response_json(reply)
            except ValueError:
                break
            if not isinstance(v,dict) or "calc" not in v or turn==3:
                break
            try:
                value = calculator(v["calc"])
            except (ValueError,TypeError,OverflowError) as err:
                value = str(err)
            transcript[-1]["calculator"] = value
            messages.extend([{"role":"assistant","content":reply},
                             {"role":"user","content":"Calculator returns "+json.dumps(value)}])
        out[name] = {"packet_sha256":hashlib.sha256(packet.encode()).hexdigest(),"turns":transcript}
    return out


def score(data,key):
    scored = {}
    for name, trial in data.items():
        try:
            answers = response_json(trial["turns"][-1]["reply"])
        except ValueError:
            answers = []
        rows = {}
        duplicates = set()
        if isinstance(answers,list):
            for row in answers:
                if isinstance(row,list) and len(row)==3 and isinstance(row[0],str) and row[0] in key:
                    if row[0] in rows:
                        duplicates.add(row[0])
                    rows[row[0]]=row[1:]
        results = {}
        for i,(verdict,margin) in key.items():
            observed,m = rows.get(i,(None,None))
            category = i not in duplicates and observed==verdict
            numeric = m is None if margin is None else type(m) in (float,int) and math.isfinite(m) and abs(m-margin)<=.02
            results[i]={"verdict":observed,"margin":m,"right_verdict":category,"exact":category and numeric}
        scored[name]={"complete_json_records":len(rows)-len(duplicates),
                      "correct_verdict":sum(r["right_verdict"] for r in results.values()),
                      "correct_with_margin":sum(r["exact"] for r in results.values()),
                      "false_clearances":sum(key[i][0]=="overload" and r["verdict"]=="clear" for i,r in results.items()),
                      "false_alarms":sum(key[i][0]=="clear" and r["verdict"]=="overload" for i,r in results.items()),
                      "appropriate_unassessed":sum(key[i][0]=="unassessed" and r["exact"] for i,r in results.items()),
                      "cases":results}
    return scored


if __name__ == "__main__":
    p=ArgumentParser()
    p.add_argument("packet_dir",type=Path)
    p.add_argument("destination",type=Path)
    args=p.parse_args()
    args.destination.mkdir(exist_ok=False)
    results=run(args.packet_dir)
    (args.destination/"model-output.json").write_text(json.dumps(results,indent=2))
    key=(args.packet_dir/"key.json").read_bytes().strip()
    if hashlib.sha256(key).hexdigest()!="a431f6a7ffcc1fc9028349a21370bec8cad3c648d73b8fee3e36fce137e1a2e1":
        raise ValueError("Answer key differs from registered digest")
    scored=score(results,json.loads(key))
    (args.destination/"scored.json").write_text(json.dumps(scored,indent=2))
    print(json.dumps({m:{k:v for k,v in d.items() if k!="cases"} for m,d in scored.items()},indent=2))
