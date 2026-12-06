"""Experiment lineage view: which landed experiment names which earlier one.

Reads pinned experiment READMEs (bytes checked against a sha256 pin file),
finds names of landed experiments inside them, and classes every edge by the
declared landing order. Stdlib only, offline, no clock in the output, no
randomness. Exit 0: the observed table equals the declared table. Exit 1: it
does not. Exit 2: DENY (empty stdout, one stderr line `DENY <code>: <detail>`).
"""

import hashlib
import json
import os
import re
import sys
import time

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
EXIT_OK = 0
EXIT_MISMATCH = 1
EXIT_DENY = 2

DENY_CODES = ("missing_input", "bad_json", "unknown_key", "pin_mismatch",
              "unpinned_input", "timeout")
OK = "ok"
CITES_LATER = "cites_later"
UNRESOLVED = "unresolved"
UNMAPPED = "unmapped"
ORDER_UNKNOWN = "order_unknown"
CLASSES = (OK, CITES_LATER, UNRESOLVED, UNMAPPED, ORDER_UNKNOWN)

MAX_JSON = 65536
MAX_README = 1048576
MAX_PINS = 200
MAX_LANDED = 2000
MAX_DEPTH = 6

COUNTED_KINDS = ("backtick", "plain", "path")

SLUG_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)+")
PIN_LINE_RE = re.compile(
    r"([0-9a-f]{64})  (experiments/([0-9]{4}-[0-9]{2}-[0-9]{2})/([a-z0-9]+(?:-[a-z0-9]+)+)/README\.md)")
DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
TABLE_LINE_RE = re.compile(
    r"([a-z0-9]+(?:-[a-z0-9]+)+) (ok|cites_later|unresolved|unmapped|order_unknown) ([A-Za-z0-9#-]+)")
NAME_RE = re.compile(
    r"(?<![A-Za-z0-9_-])(?:w[0-9]{2}|mb|[0-9]{2})(?:-[a-z0-9]+)+(?![A-Za-z0-9_-])")
PR_RE = re.compile(r"(?<![A-Za-z0-9])PR #([1-9][0-9]{0,5})(?![0-9])")
PULL_RE = re.compile(r"pull/([1-9][0-9]{0,5})(?![0-9])")


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code, detail)
        self.code = code
        self.detail = detail


def clean(text):
    """One printable line for a DENY detail."""
    out = "".join(ch if 32 <= ord(ch) < 127 else "?" for ch in str(text))
    return out[:160]


class Clock(object):
    """A wall-clock budget. Reaching it is DENY timeout; there is no other expiry outcome."""

    def __init__(self, seconds):
        self.seconds = seconds
        self.deadline = time.monotonic() + seconds

    def check(self):
        if time.monotonic() >= self.deadline:
            raise Deny("timeout", "deadline of %d seconds reached (on_expiry DENY)" % self.seconds)


# ---------------------------------------------------------------- input


def read_bytes(root, rel, limit, clock):
    clock.check()
    path = os.path.join(root, *rel.split("/"))
    if os.path.islink(path):
        raise Deny("bad_json", "%s is a symbolic link" % rel)
    if not os.path.isfile(path):
        raise Deny("missing_input", "%s is missing" % rel)
    try:
        with open(path, "rb") as fh:
            data = fh.read(limit + 1)
    except OSError:
        raise Deny("missing_input", "%s is unreadable" % rel)
    if len(data) > limit:
        raise Deny("bad_json", "%s is larger than %d bytes" % (rel, limit))
    return data


def decode(data, rel):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_json", "%s is not UTF-8" % rel)
    if "\r" in text:
        raise Deny("bad_json", "%s contains a carriage return" % rel)
    return text


def no_dupes(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError("duplicate key %r" % key)
        seen[key] = value
    return seen


def no_constant(name):
    raise ValueError("constant %s" % name)


def depth_of(value, level=1):
    if level > MAX_DEPTH:
        return level
    if isinstance(value, dict):
        return max([depth_of(v, level + 1) for v in value.values()] + [level])
    if isinstance(value, list):
        return max([depth_of(v, level + 1) for v in value] + [level])
    return level


def load_json(root, rel, clock):
    text = decode(read_bytes(root, rel, MAX_JSON, clock), rel)
    try:
        value = json.loads(text, object_pairs_hook=no_dupes, parse_constant=no_constant)
    except (ValueError, RecursionError) as exc:
        raise Deny("bad_json", "%s is not valid JSON (%s)" % (rel, clean(exc)))
    if depth_of(value) > MAX_DEPTH:
        raise Deny("bad_json", "%s is nested deeper than %d" % (rel, MAX_DEPTH))
    return value


def exact_keys(obj, want, where):
    if type(obj) is not dict:
        raise Deny("bad_json", "%s is not an object" % where)
    for key in sorted(obj):
        if key not in want:
            raise Deny("unknown_key", "%s has unknown key %s" % (where, clean(repr(key))))
    for key in want:
        if key not in obj:
            raise Deny("bad_json", "%s lacks key %s" % (where, key))


def valid_date(text):
    if type(text) is not str or not DATE_RE.fullmatch(text):
        return False
    year, month, day = int(text[0:4]), int(text[5:7]), int(text[8:10])
    if year < 2000 or month < 1 or month > 12 or day < 1:
        return False
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    days = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    return day <= days[month - 1]


def load_landed(root, clock):
    obj = load_json(root, "landed.json", clock)
    exact_keys(obj, ("experiments",), "landed.json")
    entries = obj["experiments"]
    if type(entries) is not list or not entries or len(entries) > MAX_LANDED:
        raise Deny("bad_json", "landed.json experiments must be a non-empty list")
    landed = {}
    for i, entry in enumerate(entries):
        where = "landed.json experiments[%d]" % i
        exact_keys(entry, ("slug", "date", "pr"), where)
        slug, date, pr = entry["slug"], entry["date"], entry["pr"]
        if type(slug) is not str or len(slug) > 80 or not SLUG_RE.fullmatch(slug):
            raise Deny("bad_json", "%s slug is not a lowercase hyphenated name" % where)
        if not valid_date(date):
            raise Deny("bad_json", "%s date is not a real YYYY-MM-DD" % where)
        if type(pr) is not int or pr < 1 or pr > 999999:
            raise Deny("bad_json", "%s pr must be an int from 1 to 999999" % where)
        if slug in landed:
            raise Deny("bad_json", "landed.json repeats slug %s" % slug)
        landed[slug] = {"date": date, "pr": pr}
    return landed


def load_prefixes(root, clock):
    obj = load_json(root, "prefixes.json", clock)
    exact_keys(obj, ("slug_prefixes",), "prefixes.json")
    items = obj["slug_prefixes"]
    if type(items) is not list or len(items) > 200:
        raise Deny("bad_json", "prefixes.json slug_prefixes must be a list")
    seen = set()
    for item in items:
        if type(item) is not str or not re.fullmatch(r"[a-z0-9]{1,8}", item):
            raise Deny("bad_json", "prefixes.json has a prefix that is not 1 to 8 lowercase letters or digits")
        if item in seen:
            raise Deny("bad_json", "prefixes.json repeats prefix %s" % item)
        seen.add(item)
    return seen


def load_pins(root, clock):
    text = decode(read_bytes(root, "pins.txt", MAX_JSON, clock), "pins.txt")
    if not text.endswith("\n") or text.endswith("\n\n"):
        raise Deny("bad_json", "pins.txt must end with exactly one newline")
    lines = text[:-1].split("\n")
    if len(lines) > MAX_PINS:
        raise Deny("bad_json", "pins.txt has more than %d lines" % MAX_PINS)
    pins = {}
    for n, line in enumerate(lines, 1):
        m = PIN_LINE_RE.fullmatch(line)
        if not m:
            raise Deny("bad_json", "pins.txt line %d is not `<sha256>  <repo path>`" % n)
        path = m.group(2)
        if path in pins:
            raise Deny("bad_json", "pins.txt repeats %s" % path)
        pins[path] = {"sha256": m.group(1), "date": m.group(3), "slug": m.group(4)}
    return pins


def load_declared(root, clock):
    text = decode(read_bytes(root, "declared.txt", MAX_JSON, clock), "declared.txt")
    if text == "":
        return []
    if not text.endswith("\n") or text.endswith("\n\n"):
        raise Deny("bad_json", "declared.txt must end with exactly one newline")
    rows = []
    for n, line in enumerate(text[:-1].split("\n"), 1):
        if not TABLE_LINE_RE.fullmatch(line):
            raise Deny("bad_json", "declared.txt line %d is not `<citing> <class> <cited>`" % n)
        rows.append(line)
    return rows


def walk_files(root, clock):
    base = os.path.join(root, "experiments")
    found = []
    if not os.path.isdir(base):
        return found
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        clock.check()
        dirnames.sort()
        for name in sorted(filenames + [d for d in dirnames if os.path.islink(os.path.join(dirpath, d))]):
            rel = os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/")
            found.append(rel)
    return sorted(found)


def load_readmes(root, pins, landed, clock):
    for rel in walk_files(root, clock):
        if rel not in pins:
            raise Deny("unpinned_input", "%s is not listed in pins.txt" % rel)
    readmes = {}
    for rel in sorted(pins):
        pin = pins[rel]
        data = read_bytes(root, rel, MAX_README, clock)
        digest = hashlib.sha256(data).hexdigest()
        want = pin["sha256"]
        if digest != want:
            raise Deny("pin_mismatch", "%s sha256 is %s, pinned %s" % (rel, digest[:12], want[:12]))
        text = decode(data, rel)
        slug = pin["slug"]
        if slug not in landed or landed[slug]["date"] != pin["date"]:
            raise Deny("bad_json", "%s is not a landed experiment of that date" % rel)
        readmes[slug] = {"path": rel, "text": text}
    return readmes


# ---------------------------------------------------------------- reading names


def name_matches(text, landed):
    """Whole-token names of the shape wNN-..., mb-... or NN-... (position, name)."""
    return [(m.start(), m.group(0)) for m in NAME_RE.finditer(text)]


def kind_of(text, start, end):
    before = text[start - 1] if start > 0 else ""
    after = text[end] if end < len(text) else ""
    if before == "/" or after == "/":
        return "path"
    if before == "`" and after == "`":
        return "backtick"
    return "plain"


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def mentions(text, landed):
    """All mentions in text order: (line, kind, ref) with ref ('name', x) or ('pr', n)."""
    found = []
    for pos, name in name_matches(text, landed):
        if not re.search(r"[a-z]", name):
            continue
        kind = kind_of(text, pos, pos + len(name))
        if kind not in COUNTED_KINDS:
            continue
        found.append((pos, line_of(text, pos), kind, ("name", name)))
    for regex in (PR_RE, PULL_RE):
        for m in regex.finditer(text):
            found.append((m.start(), line_of(text, m.start()), "pr", ("pr", int(m.group(1)))))
    found.sort(key=lambda item: item[0])
    return [(line, kind, ref) for _, line, kind, ref in found]


def order_class(cited, citing, landed):
    a = (landed[cited]["date"], landed[cited]["pr"])
    b = (landed[citing]["date"], landed[citing]["pr"])
    if a == b:
        return ORDER_UNKNOWN
    return OK if a < b else CITES_LATER


def analyze(landed, prefixes, readmes, clock):
    """Return (rows, evidence). rows: sorted (citing, class, cited); evidence: row -> [(line, kind)]."""
    by_pr = {}
    for slug in sorted(landed):
        by_pr.setdefault(landed[slug]["pr"], []).append(slug)
    evidence = {}
    for citing in sorted(readmes):
        clock.check()
        for line, kind, ref in mentions(readmes[citing]["text"], landed):
            if ref[0] == "pr":
                slugs = by_pr.get(ref[1], [])
                if len(slugs) != 1:
                    row = (citing, UNRESOLVED, "PR#%d" % ref[1])
                    evidence.setdefault(row, []).append((line, kind))
                    continue
                name = slugs[0]
            else:
                name = ref[1]
            if name == citing:
                continue
            prefix = name.split("-", 1)[0]
            if prefix not in prefixes:
                cls = UNMAPPED
            elif name not in landed:
                cls = UNRESOLVED
            else:
                cls = order_class(name, citing, landed)
            evidence.setdefault((citing, cls, name), []).append((line, kind))
    rows = sorted(evidence, key=lambda r: (r[0], r[2], r[1]))
    return rows, evidence


def row_text(row):
    return "%s %s %s" % row


def compare(observed, declared):
    """Row by row, in order: a swap with equal contents still differs."""
    return observed == declared


# ---------------------------------------------------------------- report


def render(rows, evidence, readmes, state, declared, observed_lines):
    out = []
    out.append("# Experiment lineage view")
    out.append("")
    out.append('TIMEOUT seconds=300 on_expiry=DENY; order = (date, pr); HOLD order_unknown is not an edge and not a success')
    out.append("")
    out.append("## Edges (citing names an earlier experiment)")
    out.append("")
    edges = [r for r in rows if r[1] == OK]
    if edges:
        out.append("| citing | cited | seen at |")
        out.append("|---|---|---|")
        for row in edges:
            seen = ", ".join("L%d %s" % item for item in evidence[row])
            out.append("| %s | %s | %s |" % (row[0], row[2], seen))
    else:
        out.append("none")
    out.append("")
    out.append("## Built on by")
    out.append("")
    built = {}
    for citing, _, cited in edges:
        built.setdefault(cited, []).append(citing)
    if built:
        for cited in sorted(built):
            out.append("- %s: %s" % (cited, ", ".join(sorted(built[cited]))))
    else:
        out.append("none")
    out.append("")
    out.append("## READMEs naming no earlier experiment")
    out.append("")
    citing_ok = set(r[0] for r in edges)
    quiet = [s for s in sorted(readmes) if s not in citing_ok]
    out.append(", ".join(quiet) if quiet else "none")
    out.append("")
    out.append("## Flags (never counted as edges)")
    out.append("")
    flags = [r for r in rows if r[1] != OK]
    if flags:
        for row in flags:
            label = "HOLD order_unknown" if row[1] == ORDER_UNKNOWN else row[1]
            seen = ", ".join("L%d %s" % item for item in evidence[row])
            out.append("- %s: %s -> %s (%s)" % (label, row[0], row[2], seen))
    else:
        out.append("none")
    out.append("")
    out.append("## Table")
    out.append("")
    out.append("```")
    out.extend(observed_lines)
    out.append("```")
    out.append("")
    if state == "match":
        out.append("Declared table: MATCH (%d rows)" % len(declared))
    else:
        out.append("Declared table: MISMATCH")
        for line in observed_lines:
            if line not in declared:
                out.append("- observed only: %s" % line)
        for line in declared:
            if line not in observed_lines:
                out.append("- declared only: %s" % line)
        if sorted(observed_lines) == sorted(declared):
            out.append("- same rows, different order")
    out.append("")
    return "\n".join(out)


def run(root, seconds=TIMEOUT["seconds"]):
    """Return (stdout_text, exit_code); raises Deny."""
    clock = Clock(seconds)
    clock.check()
    if not os.path.isdir(root):
        raise Deny("missing_input", "case directory %s is missing" % clean(root))
    landed = load_landed(root, clock)
    prefixes = load_prefixes(root, clock)
    pins = load_pins(root, clock)
    declared = load_declared(root, clock)
    readmes = load_readmes(root, pins, landed, clock)
    rows, evidence = analyze(landed, prefixes, readmes, clock)
    observed = [row_text(r) for r in rows]
    state = "match" if compare(observed, declared) else "mismatch"
    text = render(rows, evidence, readmes, state, declared, observed)
    return text, (EXIT_OK if state == "match" else EXIT_MISMATCH)


def parse_args(argv):
    case, seconds = None, TIMEOUT["seconds"]
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--timeout":
            if i + 1 >= len(argv) or not re.fullmatch(r"[0-9]{1,6}", argv[i + 1]):
                raise Deny("bad_json", "--timeout needs a whole number of seconds")
            seconds = int(argv[i + 1])
            i += 2
        elif arg.startswith("--"):
            raise Deny("unknown_key", "unknown option %s" % clean(arg))
        elif case is None:
            case = arg
            i += 1
        else:
            raise Deny("unknown_key", "unexpected argument %s" % clean(arg))
    if case is None:
        raise Deny("missing_input", "usage: lineage.py CASE_DIR [--timeout SECONDS]")
    return case, seconds


def main(argv, out, err):
    try:
        case, seconds = parse_args(argv)
        text, code = run(case, seconds)
    except Deny as exc:
        err.write("DENY %s: %s\n" % (exc.code, clean(exc.detail)))
        return EXIT_DENY
    out.write(text)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr))
