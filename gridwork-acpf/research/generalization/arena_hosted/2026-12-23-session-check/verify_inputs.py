"""Run from a checkout of the contributor branch using Python 3.10+."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parents[2]
GENERAL = RESEARCH / "generalization"
CONTINUED = RESEARCH / "continued"
HASHES = {
    "ref_offline_first.m": "440a568e6aefbe78f8862ca6dc94fecfd619e20c7b0bc716798148071cde1d63",
    "ref_online_first.m": "1164d74015dd2bbac9c120f14acdc3aded95cc3c8c1497a1bf56a85663952703",
    "q30_ab.m": "b7bd69898923bb81519f8f0bf178037d1d0a53a1705bdcc04a46378704b9f742",
    "q30_ba.m": "fd406d9bc94f1e3aa7b91977170b849ef41e497cd26db031a628e8e05db80275",
    "rts73_redispatched.m": "40151bd64b6616cb99ac9b1279102f5bb7bbd47761c98af63bdc8e5f610cabdd",
}


def verify():
    original = json.loads((HERE.parent / "ledger.json").read_bytes())
    if set(original["completed"]) != {"pv_offline_first", "pv_online_first"}:
        raise ValueError("Earlier hosted evidence changed")
    for name, digest in HASHES.items():
        if name.startswith("rts73"):
            with ZipFile(CONTINUED / "redispatch_control/PowerGrid_RTS73_Redispatch_Cases.zip") as archive:
                data = archive.read(name)
        else:
            folder = GENERAL / "arena_path" if name.startswith("ref_") else CONTINUED / "powerio"
            data = (folder / "fixtures" / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected source bytes for {name}")
    print("Five source identities verified. Earlier hosted ledger contains the PV pair only.")


if __name__ == "__main__":
    verify()
