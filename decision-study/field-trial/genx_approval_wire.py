"""Exercise the installed GenX server on the ordinary and blank-prefixed versions of one CSV."""
import asyncio
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from PIL import Image


async def verify(root):
    case = root / "fixture"
    results = case / "results" / "results_p1"
    results.mkdir(parents=True)
    rows = ["Resource,MA_cc_new,MA_cc_new,Total", "Zone,1,2,", "AnnualSum,0,0,0"]
    rows.extend(f"t{hour},10,20,30" for hour in range(24))
    (results / "time_weights.csv").write_text("Weight\n" + "1\n" * 24)
    env = {**os.environ, "POWERIO_MCP_ALLOWED_ROOTS": str(root)}
    params = StdioServerParameters(command=sys.executable, args=["-m", "powermcp", "run", "genx"], env=env)
    async with stdio_client(params) as pipes, ClientSession(*pipes) as session:
        await session.initialize()
        assert "plot_diurnal_generation" in {tool.name for tool in (await session.list_tools()).tools}
        ordinary = {}
        for mode, prefix in (("ordinary", ""), ("blank", "\n"), ("whitespace", "\n \t\n")):
            (results / "power.csv").write_text(prefix + "\n".join(rows), encoding="utf-8")
            for zone in ("all", "1", "2"):
                image_path = root / f"{mode}-{zone}.png"
                args = {"case_dir": str(case), "output_path": str(image_path), "period": 1,
                        "zones": zone, "labels": "Generation"}
                response = await session.call_tool("plot_diurnal_generation", args)
                assert not response.is_error, response.content
                report = json.loads(response.content[0].text)
                assert report.get("success") and report["tech_groups"] == ["Natural Gas"], report
                with Image.open(image_path) as plot:
                    assert plot.format == "PNG" and min(plot.size) > 100
                    pixels = plot.convert("RGB").tobytes()
                if mode == "ordinary":
                    ordinary[zone] = pixels
                else:
                    assert pixels == ordinary[zone]
                print("GenX installed stdio", mode, zone, image_path.stat().st_size, "bytes")


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        asyncio.run(asyncio.wait_for(verify(Path(temp).resolve()), timeout=110))
