"""Check byte-for-byte native output parity using the pinned Rust writer twice.

Run only in the disposable upstream checkout prepared by the CI job. Each source
file is restored to its incoming state before the script exits.
"""
import hashlib
import json
from pathlib import Path
import subprocess


def invoke(command, **kwargs):
    return subprocess.run(command, check=True, capture_output=True,text=True,**kwargs).stdout


def capture(source, path):
    marker = "    #[test]\n    fn writer_substitutes_one_kv_for_zero_base_kv() {"
    probe = '''    #[test]
    fn reviewer_native_parity() {
        let mut net = test_net(vec![test_bus(1, BusType::Ref), test_bus(2, BusType::Pq)]);
        net.buses_mut()[0].base_kv = 138.0;
        net.buses_mut()[1].base_kv = 230.0;
        net.shunts_mut().push(Shunt::new(BusId(1), 0.0, 2.5));
        for (uid, charging) in [("tx-east", 0.12), ("tx-west", 0.08)] {
            let mut branch = test_branch(1, 2, 1.0);
            branch.uid = Some(uid.to_owned());
            branch.b = charging;
            net.branches_mut().push(branch);
        }
        let out = write_pandapower_json(&net);
        println!("PROBE_NATIVE={}", serde_json::to_string(&out.text).unwrap());
        let warnings: Vec<_> = out.diagnostics.iter().map(|d| d.message()).collect();
        println!("PROBE_NOTES={}", serde_json::to_string(&warnings).unwrap());
        let map = element_map::finish(out.element_map, &mut Vec::new()).unwrap().unwrap();
        println!("PROBE_MAP={}", map.to_json());
    }

'''
    if source.count(marker) != 1:
        raise ValueError("Expected one pinned Rust test anchor")
    path.write_text(source.replace(marker,probe+marker))
    logs = invoke(["cargo","test","--locked","-p","powerio-tx","--lib","reviewer_native_parity","--","--nocapture"])
    if "1 passed" not in logs:
        raise RuntimeError(logs[-3000:])
    return {key:json.loads(next(l.split("=",1)[1] for l in logs.splitlines() if l.startswith("PROBE_"+key+"=")))
            for key in ("NATIVE","NOTES","MAP")}


def main():
    files = [Path("powerio-tx/src/format/pandapower.rs"),Path("powerio-core/src/element_map.rs")]
    if invoke(["git","rev-parse","HEAD"]).strip() != "deaec0de574e1418d7ea8095fd72654ad1b85e11":
        raise ValueError("Requires the exact PowerIO v0.12.5 test checkout")
    patched = [p.read_bytes() for p in files]
    try:
        pair = {"patched":capture(patched[0].decode(),files[0])}
        baseline = [invoke(["git","show",f"HEAD:{p.as_posix()}"]) for p in files]
        files[1].write_text(baseline[1])
        pair["released"] = capture(baseline[0],files[0])
    finally:
        for p,data in zip(files,patched):
            p.write_bytes(data)
    before,after = pair["released"],pair["patched"]
    assert before["NATIVE"] == after["NATIVE"]
    assert before["NOTES"] == after["NOTES"]
    stripped = json.loads(json.dumps(after["MAP"]))
    for row in stripped["branch"].values():
        row.pop("terminal_charging",None)
    assert stripped == before["MAP"]
    print("OWNERSHIP_PARITY="+json.dumps({
        "upstream_commit":"deaec0de574e1418d7ea8095fd72654ad1b85e11",
        "native_equal":True,"warnings_equal":True,"existing_map_equal":True,
        "native_sha256":hashlib.sha256(before["NATIVE"].encode()).hexdigest(),
        "native_bytes":len(before["NATIVE"].encode()),"patched_map":after["MAP"],
        "released_map":before["MAP"],"warnings":after["NOTES"]},separators=(",",":")))


if __name__=="__main__":
    main()
