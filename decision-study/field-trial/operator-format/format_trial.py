"""Structured-output arm, evaluated separately after the free-form trial."""
import json
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"operator"))
from operator_trial import score

def choose(packet):
    ids=["J6","F1","C4","R9","V2","D5","P8","S3"]
    grammar='root ::= "[" ws row (ws "," ws row){7} ws "]"\n'
    grammar+='row ::= "[" ws id ws "," ws verdict ws "," ws value ws "]"\n'
    grammar+='id ::= '+" | ".join(json.dumps(json.dumps(s)) for s in ids)+"\n"
    grammar+='verdict ::= '+" | ".join(json.dumps(json.dumps(s)) for s in ["clear","overload","unassessed"])+"\n"
    grammar+='value ::= "null" | "-"? ("0" | [1-9] [0-9]{0,3}) "." [0-9] [0-9]\n'
    grammar+=r'ws ::= [ \t\n]{0,2}'
    prompt="<|im_start|>system\nFollow the packet and give the requested array.<|im_end|>\n<|im_start|>user\n"+packet+"<|im_end|>\n<|im_start|>assistant\n"
    payload={"prompt":prompt,"grammar":grammar,"temperature":0,"seed":5043,"n_predict":768,"cache_prompt":False}
    request=Request("http://127.0.0.1:8188/completion",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
    with urlopen(request,timeout=400) as response:
        return json.load(response)["content"]

if __name__=="__main__":
    packets,outdir=map(Path,sys.argv[1:])
    for i in range(120):
        try:
            with urlopen("http://127.0.0.1:8188/health",timeout=2) as response:
                if response.status==200: break
        except OSError: time.sleep(1)
    predictions={}
    for name in ("original-1","candidate-1","candidate-2","original-2"):
        predictions[name]={"turns":[{"reply":choose((packets/(name+".txt")).read_text())}]}
    outdir.mkdir()
    (outdir/"model-output.json").write_text(json.dumps(predictions,indent=2))
    result=score(predictions,json.loads((packets/"key.json").read_text()))
    (outdir/"scored.json").write_text(json.dumps(result,indent=2))
    print("FORMAT_SUMMARY "+json.dumps({k:{n:v for n,v in row.items() if n!='cases'} for k,row in result.items()}))
