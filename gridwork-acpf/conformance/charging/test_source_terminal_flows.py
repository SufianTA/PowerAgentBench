import json
import math
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import unittest

from source_terminal_flows import source_terminal_flows


HERE = Path(__file__).resolve().parent
FORENSICS = HERE.parent / "forensics"


def example():
    branch = dict(from_bus="a", to_bus="b", p_from_mw=11., q_from_mvar=3.,
                  p_to_mw=-10., q_to_mvar=-2.)
    branches = [dict(circuit_id="line", **branch), dict(circuit_id="transformer", **branch)]
    shunts = [dict(shunt_id="p", bus="a", p_mw=1., q_mvar=4., kind="physical"),
              dict(shunt_id="x", bus="a", p_mw=-2., q_mvar=5., kind="conversion_generated"),
              dict(shunt_id="y", bus="b", p_mw=3., q_mvar=-6., kind="conversion_generated"),
              dict(shunt_id="z", bus="a", p_mw=1., q_mvar=-2., kind="conversion_generated")]
    owner = dict(circuit_id="transformer", provenance="explicit converter fixture map")
    assignments = [dict(shunt_id=sid, end=end, **owner) for sid, end in
                   (("x", "from"), ("y", "to"), ("z", "from"))]
    return dict(branches=branches, shunts=shunts, ownership=assignments)


def cli(data):
    return subprocess.run([sys.executable, str(HERE / "source_terminal_flows.py")],
                          input=json.dumps(data), capture_output=True, text=True, check=False)


class SourceTerminalsTest(unittest.TestCase):
    def test_parallel_circuits_physical_shunt_conservation_and_receipt(self):
        data = example()
        original = deepcopy(data)
        result = source_terminal_flows(**data)
        self.assertEqual(result["source_branches"][0], data["branches"][0])
        corrected = result["source_branches"][1]
        self.assertEqual([corrected[k] for k in ("p_from_mw","q_from_mvar","p_to_mw","q_to_mvar")],
                         [10., 6., -7., -8.])
        self.assertEqual(result["retained_physical_shunts"], [data["shunts"][0]])
        self.assertEqual([a["shunt_id"] for a in result["attributions"]], ["x","y","z"])
        self.assertEqual(result["attributions"][0]["provenance"], data["ownership"][0]["provenance"])
        for end, bus in (("from","a"),("to","b")):
            for quantity, unit in (("p","mw"),("q","mvar")):
                branch_col = f"{quantity}_{end}_{unit}"
                shunt_col = f"{quantity}_{unit}"
                def total(branches, shunts):
                    return (sum(b[branch_col] for b in branches) +
                            sum(s[shunt_col] for s in shunts if s["bus"] == bus))
                self.assertEqual(total(data["branches"], data["shunts"]),
                                 total(result["source_branches"], result["retained_physical_shunts"]))
        self.assertEqual(data, original)
        self.assertEqual(result["native"], original)
        result["source_branches"][0]["from_bus"] = "changed"
        result["attributions"][0]["provenance"] = "changed"
        result["native"]["shunts"][0]["bus"] = "changed"
        self.assertEqual(data, original)

    def test_invalid_ownership_is_rejected(self):
        edits = [
            lambda d: d["branches"].append(d["branches"][0]),
            lambda d: d["shunts"].append(d["shunts"][0]),
            lambda d: d["ownership"].append(d["ownership"][0]),
            lambda d: d["ownership"].pop(),
            lambda d: d["ownership"][0].update(shunt_id="p"),
            lambda d: d["ownership"][0].update(shunt_id="missing"),
            lambda d: d["ownership"][0].update(circuit_id="missing"),
            lambda d: d["ownership"][0].update(end="to"),
            lambda d: d["ownership"][0].update(end="neither"),
            lambda d: d["ownership"][0].pop("provenance"),
            lambda d: d["branches"][0].update(q_to_mvar=math.inf),
            lambda d: d["shunts"][0].update(p_mw=math.nan),
            lambda d: d["shunts"][1].update(q_mvar=True),
            lambda d: d["shunts"][0].update(kind="unknown"),
        ]
        for edit in edits:
            with self.subTest(edit=edit):
                data = example()
                edit(data)
                with self.assertRaises(ValueError):
                    source_terminal_flows(**data)

    def test_cli_returns_json_or_fails_without_partial_rows(self):
        data = example()
        good = cli(data)
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertEqual(json.loads(good.stdout), source_terminal_flows(**data))
        data["ownership"] = []
        bad = cli(data)
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(bad.stdout, "")
        self.assertIn("unassigned", bad.stderr)

    def test_exported_metadata_targets_parallel_devices_without_endpoint_inference(self):
        data = example()
        del data["ownership"]
        shunts = data["shunts"]
        for i, shunt in enumerate(shunts):
            shunt.update(shunt_id="shunt:" + shunt["shunt_id"], native_index=i)
        data["branches"].reverse()
        data["shunts"].reverse()
        def ref(key, index):
            return dict(table="shunt", key=key, index=index)
        data["powerio_id_map"] = {"branch": {
            "transformer": {"flip": True, "terminal_charging": {"from": ref("x",1), "to": ref("y",2)}},
            "line": {"terminal_charging": {"from": ref("z",3)}}}}
        # x and z share the identical physical bus, but belong to different source circuits.
        answer = cli(data)
        self.assertEqual(answer.returncode, 0, answer.stderr)
        out = json.loads(answer.stdout)
        by_id = {r["circuit_id"]:r for r in out["source_branches"]}
        self.assertEqual([by_id["transformer"]["p_from_mw"], by_id["line"]["p_from_mw"]],[9.,12.])
        self.assertEqual([by_id["transformer"]["q_from_mvar"], by_id["line"]["q_from_mvar"]],[8.,1.])
        self.assertEqual(out["native"]["powerio_id_map"], data["powerio_id_map"])
        unpatched = deepcopy(data)
        unpatched["powerio_id_map"] = {"branch":{"transformer":{"flip":True},"line":{}}}
        self.assertIn("unassigned", cli(unpatched).stderr)
        duplicate = deepcopy(data)
        duplicate["powerio_id_map"]["branch"]["line"]["terminal_charging"]["from"]["index"] = 1
        self.assertIn("duplicate", cli(duplicate).stderr)
        bad_index = deepcopy(data)
        bad_index["powerio_id_map"]["branch"]["line"]["terminal_charging"]["from"]["index"] = 99
        self.assertIn("native index differs", cli(bad_index).stderr)

    def test_real_powerio_pandapower_receipts_against_analytical_oracle(self):
        receipt = json.loads((FORENSICS / "powerio-pandapower.json").read_text())
        oracle = json.loads((FORENSICS / "unity-tap-expected.json").read_text())
        sidecars = json.loads((HERE / "receipt-ownership.json").read_text())["runs"]
        self.assertEqual(receipt["versions"]["powerio"], "0.12.5")
        self.assertEqual(receipt["versions"]["pandapower"], "3.3.2")
        self.assertEqual({r["converter"]["source_sha256"] for r in receipt["runs"]}, set(sidecars))
        for run in receipt["runs"]:
            with self.subTest(taps=run["source_taps"]):
                converter = run["converter"]
                mapping = converter["id_map"]
                sidecar = sidecars[converter["source_sha256"]]
                self.assertEqual(run["source_taps"], sidecar["source_taps"])
                # Source branches run 1 -> 2 in this published synthetic case.
                branches = []
                for row in run["native_branches"]:
                    cid = row["source_uid"]
                    info = mapping["branch"][cid]
                    self.assertEqual((info["table"],info["index"],info["flip"]),
                                     (row["kind"],row["native_index"],False))
                    branches.append(dict(circuit_id=cid, native_table=row["kind"],
                                         native_row=row["native_index"],
                                         from_bus=mapping["bus"]["1"]["index"],
                                         to_bus=mapping["bus"]["2"]["index"],
                                         p_from_mw=row["from_mw_mvar"][0], q_from_mvar=row["from_mw_mvar"][1],
                                         p_to_mw=row["to_mw_mvar"][0], q_to_mvar=row["to_mw_mvar"][1]))
                shunts = [dict(shunt_id=f"shunt:{s['index']}", bus=s["bus"],
                               p_mw=s["solved_mw_mvar"][0], q_mvar=s["solved_mw_mvar"][1],
                               kind="conversion_generated") for s in run["native_shunts"]]
                result = source_terminal_flows(branches, shunts, sidecar["ownership"])
                order = {"1-2":0, "1-2-2":1}
                def error(projected):
                    return max(abs(b[f"{q}_{end}_{unit}"] - oracle[f"branch_{end}_mva"][order[b["circuit_id"]]][j])
                               for b in projected for end in ("from","to")
                               for j,(q,unit) in enumerate((("p","mw"),("q","mvar"))))
                before, after = error(branches), error(result["source_branches"])
                self.assertLess(after, 1e-10)
                if shunts:
                    self.assertGreater(before, 6.)
                    # If a supplied owner lies on the same bus, topology alone cannot catch it.
                    # The independent source-terminal oracle does.
                    swap = {"1-2":"1-2-2", "1-2-2":"1-2"}
                    wrong = [dict(a,circuit_id=swap[a["circuit_id"]]) for a in sidecar["ownership"]]
                    self.assertGreater(error(source_terminal_flows(branches, shunts, wrong)["source_branches"]), 6.)
                else:
                    self.assertEqual(result["source_branches"], branches)
                print(f"PowerIO taps {run['source_taps']}: worst terminal MW/MVAr {before:.12g} -> {after:.12g}")


if __name__ == "__main__":
    unittest.main()
