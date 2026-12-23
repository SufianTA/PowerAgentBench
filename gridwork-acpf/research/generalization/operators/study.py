"""Run the frozen compiled-operator study on the three previously named sources."""
import hashlib
import json
import platform
import sys
import tarfile
from importlib.metadata import version
from pathlib import Path

from controls import example
from native_operator import measure


def run(archive):
    expected="719f514cd32a39bcf8c7421ca14e9aa57110c85f109ef30b93bde858d56d1c60"
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:
        raise ValueError("expected the released native source archive")
    results=[]
    with tarfile.open(archive) as tar:
        for name in ("case39","case300","case1888rte"):
            data=tar.extractfile("ledger/"+name+"-source.json").read()
            case=json.loads(data)
            for arm in ("stock","metered"):
                row={"case":name,"arm":arm,"source_file_sha256":hashlib.sha256(data).hexdigest()}
                try:
                    answer,_=measure(case,arm,True,name=="case1888rte")
                    row.update(answer)
                except Exception as e:
                    row.update(status="unavailable",reason=f"{type(e).__name__}: {e}")
                results.append(row)
                print(name,arm,row["status"],row.get("mismatched_rows"),row.get("reason"),flush=True)
    return {"archive_sha256":expected,"python":platform.python_version(),
            "versions":{k:version(k) for k in ("pandapower","numpy","scipy","pandas","PYPOWER")},
            "panel":results,"designed_controls":example()[2]}


def validate(data):
    for row in data["panel"]:
        assert row["status"] in ("within_tolerance","different"),row
        assert row["native_direct_vs_recovered_pu"]<1e-8,row
        assert row["mismatched_rows"]==row["native_direct_mismatched_rows"],row
        assert row["third_probe_prediction_error_pu"]<1e-8,row
        solved=row["separate_solved_run"]
        if solved["status"]=="converged":
            assert solved["operator_vs_native_max_mva"]<1e-6,row
        else:
            assert row["case"]=="case1888rte" and row["arm"]=="stock",row
    assert len(data["panel"])==6


if __name__=="__main__":
    data=run(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    validate(data)
