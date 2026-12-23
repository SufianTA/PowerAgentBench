"""Check the frozen input bytes and install read-only voltage observers."""
import hashlib
import os
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ["STUDY_DIR"])
ROOT = Path(os.environ["MATPOWER_DIR"])
HASHES = {
    "rts73_redispatched.m": "40151bd64b6616cb99ac9b1279102f5bb7bbd47761c98af63bdc8e5f610cabdd",
    "rts73_redispatched_reverse.m": "49743ce270cde92cc444c7511102f3d70ee38b60277bdc2310013c03d6e695b0",
}


def inject(relative, anchor, addition):
    path = ROOT / relative
    source = path.read_text()
    assert source.count(anchor) == 1, path
    path.write_text(source.replace(anchor, anchor + "\n" + addition))


if __name__ == "__main__":
    archive = HERE.parent / "PowerGrid_RTS73_Redispatch_Cases.zip"
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == "15906c5206ae0bf53c9ba2556402adbaaf7f4b467acc7a35fe63aa856894d6b4"
    with ZipFile(archive) as z:
        for name, digest in HASHES.items():
            data = z.read(name)
            assert hashlib.sha256(data).hexdigest() == digest
            (OUT / name).write_bytes(data)
    inject("lib/+mp/mm_shared_pfcpf_acps.m", "[v_, z_] = obj.convert_x_m2n(x, nm, 1);",
           "            cold_trace(v_, 'mpcore');")
    inject("lib/newtonpf.m", "\nV = V0;", "cold_trace(V0, 'legacy');")
