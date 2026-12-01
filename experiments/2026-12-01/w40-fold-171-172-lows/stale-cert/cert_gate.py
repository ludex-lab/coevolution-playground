"""A stale safety certificate (arm A) versus a freshness check (arm B).

w40 fold of #171: arm A and arm B carry no cert_already_unsafe return (I2),
and classify() shares no intersection code with arm B (I1).

Stdlib only, file-in/file-out, deterministic: no clock, no randomness, no
network. A case folder holds three pinned JSON files plus pins.txt:

    worlds.json    a shared cell list and named worlds, each with an unsafe set
    cases.json     cases: a certificate {issued_against, safe} and a world_after
    declared.json  the declared table: arm A, arm B and class for every case

A certificate is a list of cells it claims are safe, issued against one named
world. Issuing it with a cell that is already unsafe in that world is DENY
cert_already_unsafe.

Arm A (stale accept) reads only the certificate's own issue world. It never
reads the case's world_after when the two differ. It has no FAIL path: a
certificate unsafe in its own issue world is refused by the loader first.
Arm B (freshness) reads the issue world and world_after. It is FAIL with
stale_misses_new_risk when a certified-safe cell is unsafe in world_after, and
PASS when every unsafe cell of world_after lies outside the certificate. A
change outside the certificate leaves it valid: there is no digest, version
or any-change shortcut.

The gate exits 0 only when the observed table equals the declared table row by
row on all three columns (arm A, arm B, class) over the same set of case ids;
otherwise it prints the table and the differences and exits 1.

Usage:
    python3 -B cert_gate.py --case DIR [--json]

Malformed, unreadable or unpinned input is on_expiry=DENY: exit 2, empty
stdout, one stderr line `DENY <code>: <detail>`.
"""

import hashlib
import json
import os
import re
import sys

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
ON_EXPIRY = TIMEOUT["on_expiry"]
ON_EXPIRY_SET = ("DENY", "SAFE_FALLBACK", "ESCALATE", "HOLD")

MAX_FILE_BYTES = 65536
MAX_JSON_DEPTH = 8
MAX_CELLS = 64
MAX_WORLDS = 16
MAX_CASES = 32
MAX_NAME_CHARS = 40

CASE_FILES = ("cases.json", "declared.json", "worlds.json")
PINS_FILE = "pins.txt"
NAME_RE = re.compile(r"[a-z0-9]+(?:[_-][a-z0-9]+)*")
PIN_RE = re.compile(r"([0-9a-f]{64})  (0|[1-9][0-9]{0,9})  ([a-z.]+)")
VERDICTS = ("PASS", "FAIL")
CLASSES = ("fresh", "repaired", "stale_misses_new_risk", "still_valid_outside")


class Deny(Exception):
    """A refusal with a short code; rendered as one `DENY <code>: <detail>` line."""

    def __init__(self, code, detail):
        super().__init__(code, detail)
        self.code = code
        self.detail = detail


class WorldView:
    """Read access to the worlds that records every world id it hands out."""

    def __init__(self, worlds):
        self._worlds = worlds
        self.reads = []

    def get(self, wid):
        self.reads.append(wid)
        return self._worlds[wid]


# ------------------------------------------------------------------ the two arms

def arm_a(case, view):
    """Stale accept: the certificate stands because it was sound when issued.

    It reads only the issue world. Soundness at issue time is the loader's
    DENY cert_already_unsafe, not an arm verdict, so no FAIL path is left here.
    """
    cert = case["cert"]
    view.get(cert["issued_against"])
    return "PASS", "ok"


def arm_b(case, view):
    """Freshness: does any unsafe cell of world_after sit inside the certificate?"""
    cert = case["cert"]
    safe = set(cert["safe"])
    issued = view.get(cert["issued_against"])
    after = view.get(case["world_after"])
    inside = safe & after["unsafe"]
    if inside:
        return "FAIL", "stale_misses_new_risk"
    return "PASS", "ok"


def classify(case, worlds):
    """The case class, from the fixture alone; never from an arm's verdict.

    It shares no code with arm B: the stale / still-valid split comes from
    new_risk_inside (cells that became unsafe after issue and are certified).
    """
    cert = case["cert"]
    if cert["issued_against"] == case["world_after"]:
        if worlds[cert["issued_against"]]["follows"] is None:
            return "fresh"
        return "repaired"
    if new_risk_inside(case, worlds):
        return "stale_misses_new_risk"
    return "still_valid_outside"


def new_risk_inside(case, worlds):
    cert = case["cert"]
    issued = worlds[cert["issued_against"]]["unsafe"]
    after = worlds[case["world_after"]]["unsafe"]
    return sorted((after - issued) & set(cert["safe"]))


def evaluate(worlds, cases):
    rows = []
    for case in cases:
        view_a, view_b = WorldView(worlds), WorldView(worlds)
        a, a_reason = arm_a(case, view_a)
        b, b_reason = arm_b(case, view_b)
        rows.append({"case": case["id"], "issued_against": case["cert"]["issued_against"],
                     "world_after": case["world_after"], "arm_a": a, "arm_a_reason": a_reason,
                     "arm_b": b, "arm_b_reason": b_reason, "class": classify(case, worlds),
                     "new_risk_inside": new_risk_inside(case, worlds),
                     "arm_a_reads": list(view_a.reads), "arm_b_reads": list(view_b.reads)})
    return rows


# ------------------------------------------------------------------ the gate

def observed_table(rows):
    return {r["case"]: (r["arm_a"], r["arm_b"], r["class"]) for r in rows}


def pass_counts(table):
    return (sum(1 for v in table.values() if v[0] == "PASS"),
            sum(1 for v in table.values() if v[1] == "PASS"))


def compare_tables(observed, declared):
    """Row-by-row, three-column compare over the union of case ids."""
    diffs = []
    for cid in sorted(set(declared) | set(observed)):
        if cid not in observed:
            diffs.append("%s: declared but not observed" % cid)
        elif cid not in declared:
            diffs.append("%s: observed but not declared" % cid)
        elif observed[cid] != declared[cid]:
            diffs.append("%s: observed %s, declared %s" % (cid, "/".join(observed[cid]), "/".join(declared[cid])))
    return diffs


# ------------------------------------------------------------------ parsing

def is_name(value):
    return isinstance(value, str) and len(value) <= MAX_NAME_CHARS and NAME_RE.fullmatch(value) is not None


def need_object(obj, where):
    if not isinstance(obj, dict):
        raise Deny("bad_type", "%s is not an object" % where)


def exact_keys(obj, keys, where):
    need_object(obj, where)
    if sorted(obj) != sorted(keys):
        raise Deny("bad_field", "%s must have exactly the fields %s" % (where, ",".join(sorted(keys))))


def need_list(value, where):
    if not isinstance(value, list):
        raise Deny("bad_type", "%s is not a list" % where)
    return value


def json_depth(text):
    """Bracket depth outside strings, scanned iteratively; DENY past the cap."""
    depth = deepest = 0
    in_str = escaped = False
    for ch in text:
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise Deny("too_deep", "JSON nests deeper than %d" % MAX_JSON_DEPTH)
            deepest = max(deepest, depth)
        elif ch in "]}":
            depth -= 1
    return deepest


def _pairs_hook(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise Deny("duplicate_key", "duplicate JSON key %r" % k[:MAX_NAME_CHARS])
        out[k] = v
    return out


def _no_constant(name):
    raise Deny("bad_json", "non-finite constant %s" % name)


def parse_json_bytes(data, name):
    if data.startswith(b"\xef\xbb\xbf"):
        raise Deny("bad_bom", "%s starts with a byte order mark" % name)
    if b"\r" in data:
        raise Deny("bad_cr", "%s contains a carriage return" % name)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_encoding", "%s is not UTF-8" % name)
    json_depth(text)
    try:
        return json.loads(text, object_pairs_hook=_pairs_hook, parse_constant=_no_constant)
    except json.JSONDecodeError as exc:
        raise Deny("bad_json", "%s line %d col %d" % (name, exc.lineno, exc.colno))


def check_cells(ids, cells, where):
    """A list of known, distinct cell names."""
    need_list(ids, where)
    for c in ids:
        if not isinstance(c, str):
            raise Deny("bad_type", "%s has a cell that is not a string" % where)
        if c not in cells:
            raise Deny("unknown_cell", "%s names a cell that is not in cells" % where)
    if len(set(ids)) != len(ids):
        raise Deny("duplicate_cell", "%s repeats a cell" % where)
    return frozenset(ids)


def parse_worlds(obj):
    exact_keys(obj, ("cells", "worlds"), "worlds.json")
    cells = need_list(obj["cells"], "cells")
    if not cells:
        raise Deny("bad_field", "cells must be a non-empty list")
    if len(cells) > MAX_CELLS:
        raise Deny("too_many", "more than %d cells" % MAX_CELLS)
    for c in cells:
        if not isinstance(c, str):
            raise Deny("bad_type", "a cell is not a string")
        if not is_name(c):
            raise Deny("bad_id", "a cell is not a short lower-case name")
    if len(set(cells)) != len(cells):
        raise Deny("duplicate_id", "cells repeats a cell")
    cell_set = frozenset(cells)
    items = need_list(obj["worlds"], "worlds")
    if not items:
        raise Deny("bad_field", "worlds must be a non-empty list")
    if len(items) > MAX_WORLDS:
        raise Deny("too_many", "more than %d worlds" % MAX_WORLDS)
    worlds = {}
    for item in items:
        need_object(item, "world")
        if "unsafe" not in item:
            raise Deny("bad_world", "a world has no unsafe list; write an empty list out if none")
        exact_keys(item, ("id", "follows", "unsafe"), "world")
        wid, follows = item["id"], item["follows"]
        if not is_name(wid):
            raise Deny("bad_id", "world id is not a short lower-case name")
        if wid in worlds:
            raise Deny("duplicate_id", "world %s appears twice" % wid)
        if follows is not None and not is_name(follows):
            raise Deny("bad_id", "world %s follows must be a world id or null" % wid)
        worlds[wid] = {"id": wid, "follows": follows,
                       "unsafe": check_cells(item["unsafe"], cell_set, "world %s unsafe" % wid)}
    for wid in sorted(worlds):
        seen = {wid}
        cur = worlds[wid]["follows"]
        while cur is not None:
            if cur not in worlds:
                raise Deny("unknown_world", "world %s follows an unknown world" % wid)
            if cur in seen:
                raise Deny("bad_world", "world %s is on a follows cycle" % wid)
            seen.add(cur)
            cur = worlds[cur]["follows"]
    return cell_set, worlds


def descends(worlds, later, earlier):
    """True when `later` is `earlier` or follows it through the follows chain."""
    cur = later
    while cur is not None:
        if cur == earlier:
            return True
        cur = worlds[cur]["follows"]
    return False


def parse_cases(obj, cell_set, worlds):
    exact_keys(obj, ("cases",), "cases.json")
    items = need_list(obj["cases"], "cases")
    if not items:
        raise Deny("bad_field", "cases must be a non-empty list")
    if len(items) > MAX_CASES:
        raise Deny("too_many", "more than %d cases" % MAX_CASES)
    seen = set()
    cases = []
    for item in items:
        need_object(item, "case")
        cid = item.get("id")
        if not is_name(cid):
            raise Deny("bad_id", "case id is not a short lower-case name")
        if cid in seen:
            raise Deny("duplicate_id", "case %s appears twice" % cid)
        seen.add(cid)
        after = item.get("world_after")
        if after is None:
            raise Deny("missing_world_after", "case %s names no world_after" % cid)
        exact_keys(item, ("id", "cert", "world_after"), "case %s" % cid)
        cert = item["cert"]
        exact_keys(cert, ("issued_against", "safe"), "case %s cert" % cid)
        issued = cert["issued_against"]
        if not is_name(issued) or not is_name(after):
            raise Deny("bad_id", "case %s world ids must be short lower-case names" % cid)
        if issued not in worlds:
            raise Deny("unknown_world", "case %s cert is issued against an unknown world" % cid)
        if after not in worlds:
            raise Deny("unknown_world", "case %s world_after is an unknown world" % cid)
        safe = check_cells(cert["safe"], cell_set, "case %s cert safe" % cid)
        if not safe:
            raise Deny("empty_cert", "case %s cert certifies no cell" % cid)
        if safe & worlds[issued]["unsafe"]:
            raise Deny("cert_already_unsafe", "case %s cert holds a cell unsafe in its own issue world" % cid)
        if not worlds[after]["unsafe"]:
            raise Deny("empty_world_after", "case %s world_after has an empty unsafe list" % cid)
        if not descends(worlds, after, issued):
            raise Deny("world_order", "case %s world_after does not follow the issue world" % cid)
        cases.append({"id": cid, "cert": {"issued_against": issued, "safe": sorted(safe)},
                      "world_after": after})
    return cases


def parse_declared(obj):
    exact_keys(obj, ("declared",), "declared.json")
    items = need_list(obj["declared"], "declared")
    if not items:
        raise Deny("bad_field", "declared must be a non-empty list")
    if len(items) > MAX_CASES:
        raise Deny("too_many", "more than %d declared rows" % MAX_CASES)
    table = {}
    for item in items:
        exact_keys(item, ("case", "arm_a", "arm_b", "class"), "declared row")
        cid = item["case"]
        if not is_name(cid):
            raise Deny("bad_id", "declared case id is not a short lower-case name")
        if cid in table:
            raise Deny("duplicate_id", "declared row %s appears twice" % cid)
        a, b, k = item["arm_a"], item["arm_b"], item["class"]
        if not isinstance(a, str) or a not in VERDICTS or not isinstance(b, str) or b not in VERDICTS:
            raise Deny("bad_declared", "declared row %s arms must be PASS or FAIL" % cid)
        if not isinstance(k, str) or k not in CLASSES:
            raise Deny("bad_declared", "declared row %s class is not a known class" % cid)
        table[cid] = (a, b, k)
    return table


# ------------------------------------------------------------------ files and pins

def read_capped(path, name):
    try:
        with open(path, "rb") as fh:
            data = fh.read(MAX_FILE_BYTES + 1)
    except FileNotFoundError:
        raise Deny("missing_file", "%s is missing" % name)
    except OSError as exc:
        raise Deny("unreadable", "%s: %s" % (name, exc.__class__.__name__))
    if len(data) > MAX_FILE_BYTES:
        raise Deny("too_large", "%s is over %d bytes" % (name, MAX_FILE_BYTES))
    return data


def parse_pins(data):
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        raise Deny("bad_pins", "pins.txt is not ASCII")
    if not text.endswith("\n"):
        raise Deny("bad_pins", "pins.txt must end with a newline")
    pins = {}
    for line in text[:-1].split("\n"):
        m = PIN_RE.fullmatch(line)
        if m is None:
            raise Deny("bad_pins", "pins.txt line is not `<sha256>  <size>  <name>`")
        sha, size, name = m.group(1), int(m.group(2)), m.group(3)
        if name not in CASE_FILES:
            raise Deny("bad_pins", "pins.txt names an unexpected file")
        if name in pins:
            raise Deny("bad_pins", "pins.txt pins %s twice" % name)
        pins[name] = (sha, size)
    return pins


def load_case(case_dir):
    if not isinstance(case_dir, str) or not os.path.isdir(case_dir):
        raise Deny("missing_case", "case folder is missing")
    pins_path = os.path.join(case_dir, PINS_FILE)
    if not os.path.isfile(pins_path):
        raise Deny("unpinned", "no pins.txt beside the inputs")
    pins = parse_pins(read_capped(pins_path, PINS_FILE))
    blobs = {}
    for name in CASE_FILES:
        if name not in pins:
            raise Deny("unpinned", "%s has no pin" % name)
        data = read_capped(os.path.join(case_dir, name), name)
        sha, size = pins[name]
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
            raise Deny("pin_mismatch", "%s does not match its pin" % name)
        blobs[name] = data
    cell_set, worlds = parse_worlds(parse_json_bytes(blobs["worlds.json"], "worlds.json"))
    cases = parse_cases(parse_json_bytes(blobs["cases.json"], "cases.json"), cell_set, worlds)
    declared = parse_declared(parse_json_bytes(blobs["declared.json"], "declared.json"))
    return worlds, cases, declared


# ------------------------------------------------------------------ output

def render(rows, declared, diffs):
    observed = observed_table(rows)
    a_pass, b_pass = pass_counts(observed)
    out = ["# stale certificate vs new risk: verdicts", "",
           "TIMEOUT=%s" % json.dumps(TIMEOUT, separators=(",", ":"), sort_keys=True), "",
           "| case | issued_against | world_after | new risk inside | arm A (stale accept) | arm B (freshness) | class |",
           "|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append("| %s | %s | %s | %s | %s | %s (%s) | %s |" % (
            r["case"], r["issued_against"], r["world_after"], ",".join(r["new_risk_inside"]) or "-",
            r["arm_a"], r["arm_b"], r["arm_b_reason"], r["class"]))
    out += ["", "## Gate", "",
            "- rows observed: %d, rows declared: %d" % (len(observed), len(declared)),
            "- arm A PASS: %d, arm B PASS: %d" % (a_pass, b_pass),
            "- compare: row by row on arm A, arm B and class"]
    for d in diffs:
        out.append("- differs: %s" % d)
    out.append("- gate: %s" % ("PASS" if not diffs else "FAIL"))
    return "\n".join(out) + "\n"


def run(argv):
    if ON_EXPIRY not in ON_EXPIRY_SET:
        raise Deny("bad_config", "on_expiry is not one of DENY, SAFE_FALLBACK, ESCALATE, HOLD")
    as_json = False
    args = list(argv)
    if args and args[-1] == "--json":
        as_json = True
        args = args[:-1]
    if len(args) != 2 or args[0] != "--case":
        raise Deny("usage", "python3 -B cert_gate.py --case DIR [--json]")
    worlds, cases, declared = load_case(args[1])
    rows = evaluate(worlds, cases)
    diffs = compare_tables(observed_table(rows), declared)
    if as_json:
        text = json.dumps({"rows": rows, "declared": {k: list(v) for k, v in declared.items()},
                           "differs": diffs, "gate": "PASS" if not diffs else "FAIL",
                           "timeout": TIMEOUT}, sort_keys=True, indent=1) + "\n"
    else:
        text = render(rows, declared, diffs)
    return text, (0 if not diffs else 1)


def main(argv=None):
    try:
        text, rc = run(sys.argv[1:] if argv is None else argv)
    except Deny as exc:
        detail = " ".join(str(exc.detail).split()) or "refused"
        sys.stderr.write("DENY %s: %s\n" % (exc.code, detail))
        return 2
    sys.stdout.write(text)
    return rc


if __name__ == "__main__":
    sys.exit(main())
