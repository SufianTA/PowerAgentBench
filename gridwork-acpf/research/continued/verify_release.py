"""Recompute the round-off, bound, census, native transfer and deployment-route receipts."""
import json
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent


def execute(path, *args, capture=False):
    result=subprocess.run([sys.executable,str(HERE/path),*args],cwd=HERE,capture_output=capture,text=True)
    if result.returncode:
        raise RuntimeError(f"{path} failed: {result.stderr or result.returncode}")
    return result.stdout if capture else None


def main():
    execute("reference/verify.py")
    computed=json.loads(execute("aggregate/verify.py",capture=True))
    if computed!=json.loads((HERE/"aggregate/endpoints.json").read_bytes()):
        raise ValueError("registered endpoint ledger differs")
    for arm, mode, bus_count, unit_count in (("stock",False,8,0),("stock",True,2,0),
                                             ("equivalent",False,8,8),("equivalent",True,8,8)):
        rows=[r for r in computed["outcomes"] if r["arm"]==arm and r["limits"]==mode]
        if len(rows)!=8 or sum(r["network_pass"] for r in rows)!=bus_count or sum(r["unit_pass"] for r in rows)!=unit_count:
            raise ValueError(f"two-bus comparison changed in {arm} limits={mode}")
    execute("identity/verify.py")
    execute("transfer/verify.py")
    execute("natural_pv/verify.py")
    execute("parallel_reference/reference_endpoints.py")
    execute("parallel_reference/crosscheck.py","natural_pv/natural.json.xz","natural_pv/states.json.xz")
    execute("census/natural/verify.py")
    execute("census/natural/verify_projection.py")
    counts=json.loads(execute("boundaries/sweep.py","verify","boundaries/native.json",capture=True))["counts"]
    if counts!={"matched":36,"disagreed":0,"unavailable":0}:
        raise ValueError("switching boundary measurements changed")
    route=execute("powerio/verify_route.py",capture=True).splitlines()
    expected=["direct basic measured 8 / 8 network passes 8 unit passes 0",
              "direct limits measured 8 / 8 network passes 2 unit passes 0",
              "powerio basic measured 8 / 8 network passes 8 unit passes 8",
              "powerio limits measured 8 / 8 network passes 8 unit passes 8"]
    if route!=expected:
        raise ValueError("shared-version converter comparison differs")
    census=json.loads((HERE/"census/census.json").read_bytes())
    widths=json.loads((HERE/"census/widths.json").read_bytes())
    records=census["cases"]
    names={row["path"] for row in records}
    if len(records)!=len(names) or names!=set(widths) or len(names)!=66:
        raise ValueError("census collection differs")
    exposed=[row for row in records if row["exposed_buses"]]
    if len(exposed)!=26 or sum(len(row["exposed_buses"]) for row in exposed)!=365:
        raise ValueError("offline-first census differs")
    matching=[row["all_online_targets_agree"] for row in widths.values()]
    if sum(bool(group) for group in matching)!=43 or sum(map(len,matching))!=2561:
        raise ValueError("online capability census differs")
    print("All primary numeric checks passed; missing measurements were retained.")


if __name__=="__main__":
    main()
