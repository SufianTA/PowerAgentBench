"""Read the literal subset of MATPOWER v2 case files without running MATLAB."""
import math
import re


class Unsupported(ValueError):
    """The source or archive does not establish the required model contract."""


NUMBER = r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"
NUM = re.compile(NUMBER)
HEAD = re.compile(r"\s*function[ \t]+mpc[ \t]*=[ \t]*[A-Za-z]\w*(?:[ \t]*\([ \t]*\))?[ \t]*;?[ \t]*(?:\n|$)")
ASSIGN = re.compile(r"\s*mpc\.([A-Za-z][A-Za-z0-9_]*)\s*=\s*")
WIDTH = {"bus": (13,), "gen": (10, 21), "branch": (13,)}
ROW = re.compile(NUMBER + r"(?:(?:[ \t]*,[ \t]*|[ \t]+)" + NUMBER + r")*")


def number(text):
    if not NUM.fullmatch(text):
        raise Unsupported("The source contains a nonliteral numeric entry")
    value = float(text)
    if not math.isfinite(value):
        raise Unsupported("All physical numbers must be finite")
    return value


def matrix(text):
    rows = []
    for line in re.split(r";|\n", text):
        line = line.strip()
        if not line:
            continue
        if not ROW.fullmatch(line):
            raise Unsupported("Matrix rows must contain literal finite numbers")
        rows.append([number(x.group()) for x in NUM.finditer(line)])
    return rows


def parse_source(raw):
    s = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    if re.search(r"(?m)^\s*%[{}]", s):
        raise Unsupported("Block comments are outside the literal case grammar")
    s = re.sub(r"%[^\n]*", "", s)
    head = HEAD.match(s)
    if not head:
        raise Unsupported("Expected a MATPOWER case function returning mpc")
    pos, values = head.end(), {}
    while s[pos:].strip() not in ("", "end", "end;"):
        m = ASSIGN.match(s, pos)
        if not m:
            raise Unsupported("Executable or unsupported source syntax")
        field, pos = m.group(1), m.end()
        if field in values or field not in {"version", "baseMVA", "bus", "branch", "gen", "gencost"}:
            raise Unsupported("Repeated or unsupported MATPOWER source field")
        if field in ("version", "baseMVA"):
            end = s.find(";", pos)
            if end < 0:
                raise Unsupported("Expected semicolon after scalar assignment")
            token = s[pos:end].strip()
            if field == "version":
                if token != "'2'":
                    raise Unsupported("Only literal MATPOWER version '2' is supported")
                values[field] = "2"
            else:
                values[field] = number(token)
            pos = end + 1
        else:
            m = re.match(r"\[([^\[\]]*)\]\s*;", s[pos:])
            if not m:
                raise Unsupported("Expected a complete literal matrix assignment")
            values[field] = matrix(m.group(1))
            pos += m.end()
    if not ({"version", "baseMVA"} | set(WIDTH)) <= values.keys() or values["baseMVA"] <= 0:
        raise Unsupported("The required MATPOWER v2 AC source matrices and positive base are missing")
    for name, widths in WIDTH.items():
        if not values[name] or any(len(r) not in widths for r in values[name]):
            raise Unsupported("Unsupported source width or empty " + name + " matrix")
    buses = [r[0] for r in values["bus"]]
    if any(not n.is_integer() or n <= 0 or n > 2**31-1 for n in buses) or len(set(buses)) != len(buses):
        raise Unsupported("Original bus identifiers must be unique positive integers")
    for r in values["bus"]:
        if r[1] not in (1, 2, 3):
            raise Unsupported("Only energized PQ, PV and slack buses are supported")
    busset = set(buses)
    if any(g[0] not in busset or g[7] not in (0,1) for g in values["gen"]):
        raise Unsupported("Generator source identifiers or statuses are unsupported")
    if any(b[0] not in busset or b[1] not in busset or b[10] not in (0,1) for b in values["branch"]):
        raise Unsupported("Branch source identifiers or statuses are unsupported")
    values.pop("gencost", None)
    return values
