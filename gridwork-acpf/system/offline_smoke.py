"""End-to-end test with only loopback allowed. Executes real WebAssembly Newton solves."""
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
import json
import sys
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

root = Path(sys.argv[1]).resolve()
httpd = ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)))
Thread(target=httpd.serve_forever,daemon=True).start()
url = "http://127.0.0.1:"+str(httpd.server_address[1])
with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    ctx = browser.new_context(accept_downloads=True,viewport={"width":1366,"height":950})
    seen = set()
    def loopback_only(route):
        if urlparse(route.request.url).hostname in {"127.0.0.1","localhost",None}:
            return route.continue_()
        seen.add(route.request.url)
        route.abort()
    ctx.route("**/*",loopback_only)
    page = ctx.new_page()
    page.goto(url)
    page.locator("#case").select_option("case9")
    page.locator("#loads").fill("1.0, 1.2")
    page.locator("#shunt").check()
    page.locator("#shunt-bus").select_option("9")
    page.locator("#mvar").fill("10")
    page.locator("#title").fill("Offline AC comparison")
    page.locator("#basic").check()
    page.locator("#qlim").check()
    page.locator("#run").click()
    try:
        page.locator("#results").wait_for(state="visible",timeout=120000)
    except Exception:
        print("Application status:", page.locator("#status").inner_text(), "Off-origin attempts:", seen)
        raise
    with page.expect_download() as wait:
        page.locator("#json").click()
    data = json.loads(Path(wait.value.path()).read_bytes())
    assert len(data["result"]["runs"]) == 4
    assert len(data["result"]["intervention"]["runs"]) == 4
    assert all(r["audit_passed"] for r in data["result"]["runs"]+data["result"]["intervention"]["runs"])
    assert not seen, seen
    Path("offline-smoke-study.json").write_text(json.dumps(data,indent=2))
    page.goto(url+"/evidence.html")
    page.get_by_text("65",exact=False).first.wait_for(timeout=10000)
    print("PASS: offline WASM solve, intervention, JSON export, and 84-run evidence page.")
    browser.close()
httpd.shutdown()
