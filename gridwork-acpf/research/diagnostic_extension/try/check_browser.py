"""Exercise the distributed Python reviewer in a real Chromium tab."""
import argparse
import json
from playwright.sync_api import expect, sync_playwright

def verify_demo(url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        for adjustment in (4, 0, -3):
            page.locator("#delta").fill(str(adjustment))
            page.get_by_role("button", name="Run source review").click()
            expect(page.locator("#status")).to_contain_text("Review complete.", timeout=120000)
            receipts = json.loads(page.locator("#receipts").text_content())
            original = receipts["original"]["solvers"]["reference"]
            adjusted = receipts["adjusted"]["solvers"]["reference"]
            assert original["hosted_manifest"]["status"] == adjusted["hosted_manifest"]["status"] == "verified"
            assert original["source_review"]["decision"] == "accepted"
            result = adjusted["source_review"]
            assert result["decision"] == ("inconsistent" if adjustment else "accepted")
            expect(page.get_by_role("status")).to_contain_text(f"Adjusted {result['decision']}.")
            if adjustment:
                w = result["witness"]
                assert (w["location"], w["quantity"], w["unit"]) == ("branch:1:from", "terminal_Q", "MVAr")
                assert (w["expected"], w["observed"], w["absolute_residual"]) == (-1, -1+adjustment, abs(adjustment))
            print(f"Adjustment {adjustment:+} MVAr: {result['decision']}", flush=True)
        browser.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    verify_demo(parser.parse_args().url)
