"""Exploratory candidate: a terminal literal bus-name list, with no evaluated code."""
import re

from literal import Unsupported, parse_source


FIELD = re.compile(r"^[ \t]*mpc\.bus_name[ \t]*=[ \t]*\{[ \t]*$", re.MULTILINE)
LABEL = re.compile(r"[ \t]*'(?:[-A-Za-z0-9 _.,+()/#:]|'')*'[ \t]*;[ \t]*")
CLOSE = re.compile(r"[ \t]*\};[ \t]*")
TRAILING = re.compile(r"\s*(?:end\s*;?\s*)?")


def parse_bus_names(raw):
    try:
        return parse_source(raw)
    except Unsupported as exc:
        if str(exc) != "Repeated or unsupported MATPOWER source field":
            raise
    source = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    matches = list(FIELD.finditer(source))
    if len(matches) != 1:
        raise Unsupported("Expected one terminal literal bus_name field")
    start = matches[0]
    lines = source[start.end():].split("\n")
    labels = 0
    for i, text in enumerate(lines):
        if not text.strip(" \t"):
            continue
        if CLOSE.fullmatch(text):
            break
        if not LABEL.fullmatch(text):
            raise Unsupported("Expected one literal bus label per row")
        labels += 1
    else:
        raise Unsupported("Incomplete bus_name list")
    tail = "\n".join(lines[i+1:])
    if not TRAILING.fullmatch(re.sub(r"(?m)^[ \t]*%[^\n]*", "", tail)):
        raise Unsupported("Only a terminal bus_name list is supported")
    # The original parser handles every byte of model syntax and any final 'end'.
    case = parse_source((source[:start.start()] + tail).encode("utf-8"))
    if labels != len(case["bus"]):
        raise Unsupported("Expected one label per original bus row")
    return case
