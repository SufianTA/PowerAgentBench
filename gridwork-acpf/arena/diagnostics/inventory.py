"""Inventory the publicly downloadable run bundles on PowerArena's four demo case pages."""
import json
import re
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.request import urlopen

SITE = "https://powerarena.dev"
CASES = ("case9", "case14", "case118", "ACTIVSg2000")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.headers = []
        self.heading = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(dict(attrs).get("href", ""))
        if tag in {"h1", "h2", "h3", "h4"}:
            self.heading = []

    def handle_data(self, data):
        if self.heading is not None:
            self.heading.append(data)

    def handle_endtag(self, tag):
        if self.heading is not None and tag in {"h1", "h2", "h3", "h4"}:
            self.headers.append(" ".join("".join(self.heading).split()))
            self.heading = None


def read(url):
    with urlopen(url, timeout=30) as r:
        return r.read()


def inventory():
    # Stop when the platform changes its inputs. A reviewer must pin the new
    # source bytes before grading them against an earlier release.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from replay import CASES as pinned_sources

    source_page = read(SITE + "/cases/").decode().lower()
    for name, (_, digest) in pinned_sources.items():
        if digest not in source_page:
            raise ValueError(f"Published source identity changed or is unavailable for {name}")

    cases = {}
    for name in CASES:
        url = f"{SITE}/cases/{name}/"
        parser = Page()
        parser.feed(read(url).decode())
        roots = set()
        for href in parser.links:
            target = urlsplit(urljoin(url, href))
            if target.scheme != "https" or target.netloc != "powerarena.dev":
                continue
            match = re.fullmatch(r"/files/([\w.-]+)/((?:bus|gen|branch)\.parquet|summary\.json)", target.path)
            if match:
                roots.add(match[1])
        cases[name] = sorted(roots)
    method = Page()
    method.feed(read(SITE+"/about/").decode())
    return {"site": SITE, "cases": cases, "published_method_headings": method.headers}


if __name__ == "__main__":
    out = inventory()
    print(json.dumps(out), flush=True)
    Path("public-inventory.json").write_text(json.dumps(out, indent=2))
