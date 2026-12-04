"""Closure gate: an empty report is not a closed finding.

Method sketch of arXiv 2612.02546 (idea only; no code, data or model calls).
Stdlib only, no network.

A row tracks one code review finding that was found before a change. After
the change, a report either still lists it or does not. The records the tools
produced are kept next to it: whether the file was selected, whether the scan
completed, whether a display filter hid the finding, and what identity
tracking says (gone, present, or no record). `source_says_fixed` is authored
ground truth for the oracle and the plants; neither arm reads it.

  Arm A: CLOSED when the finding is absent from the after-report, else OPEN.
  Arm B: OPEN when still listed. Otherwise CLOSED only when the file was
         selected, the scan completed, no display filter hid it and identity
         tracking shows it gone. Identity tracking that says the finding is
         still present gives REOPEN. Any other missing or false record gives
         HOLD (needs an independent source check), never CLOSED.

Usage: python3 -B closure_gate.py --case DIR
Exit 0 when the observed table equals the declared table row by row, 1 when
it differs, 2 on DENY (empty stdout, one stderr line `DENY <code>: <detail>`).
"""

import hashlib
import json
import os
import sys

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
ON_EXPIRY_ACCEPTED = ("DENY",)
OPEN, CLOSED, HOLD, REOPEN = "OPEN", "CLOSED", "HOLD", "REOPEN"
ARM_A_VERDICTS = (OPEN, CLOSED)
ARM_B_VERDICTS = (OPEN, CLOSED, HOLD, REOPEN)
REASONS = ("still_listed", "selection_unproven", "completion_unproven", "display_unproven",
           "identity_still_present", "identity_unproven", "evidence_complete")
GONE, PRESENT = "gone", "present"
ROW_KEYS = ("finding_id", "file", "before_found", "after_report_lists", "file_selected",
            "scan_completed", "display_filter_hides", "identity_tracked", "source_says_fixed")
STRICT_BOOLS = ("before_found", "after_report_lists", "source_says_fixed")
RECORD_BOOLS = ("file_selected", "scan_completed", "display_filter_hides")
MAX_BYTES = 65536
MAX_JSON_DEPTH = 6
MAX_ROWS = 64
MAX_TEXT = 128
PINNED = ("declared.json", "world.json")


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code)
        self.code = code
        self.detail = detail


# ---------------------------------------------------------------- strict form

def need_text(value, where):
    """Exactly str (no subclass), 1..MAX_TEXT printable characters, no '|'."""
    if type(value) is not str:
        raise Deny("bad_type", "%s must be a str" % where)
    if not value or len(value) > MAX_TEXT or not value.isprintable() or "|" in value:
        raise Deny("bad_text", "%s must be 1 to %d printable characters without |" % (where, MAX_TEXT))
    return value


def need_bool(value, where):
    if type(value) is not bool:
        raise Deny("bad_type", "%s must be true or false" % where)
    return value


def need_record(value, where):
    """A tool record: true, false, or null (the tool produced no record)."""
    if value is not None and type(value) is not bool:
        raise Deny("bad_type", "%s must be true, false or null" % where)
    return value


def need_identity(value, where):
    if value is None:
        return value
    if type(value) is not str:
        raise Deny("bad_type", "%s must be gone, present or null" % where)
    if value not in (GONE, PRESENT):
        raise Deny("bad_identity", "%s must be gone, present or null" % where)
    return value


def need_int(value, where, low):
    if type(value) is not int:
        raise Deny("bad_type", "%s must be an int" % where)
    if value < low:
        raise Deny("out_of_range", "%s must be at least %d" % (where, low))
    return value


def need_keys(obj, want, where):
    if type(obj) is not dict:
        raise Deny("bad_type", "%s must be an object" % where)
    for k in obj:
        if type(k) is not str:
            raise Deny("bad_type", "%s has a key that is not a str" % where)
    if sorted(obj) != sorted(want):
        raise Deny("bad_keys", "%s must have exactly the keys %s" % (where, ", ".join(sorted(want))))
    return obj


def check_timeout(cfg, where="timeout"):
    need_keys(cfg, ("seconds", "on_expiry"), where)
    need_int(cfg["seconds"], where + ".seconds", 1)
    if type(cfg["on_expiry"]) is not str:
        raise Deny("bad_type", "%s.on_expiry must be a str" % where)
    if cfg["on_expiry"] not in ON_EXPIRY_ACCEPTED:
        raise Deny("on_expiry", "%s.on_expiry must be DENY" % where)
    return cfg


def check_row(row, where):
    need_keys(row, ROW_KEYS, where)
    need_text(row["finding_id"], where + ".finding_id")
    need_text(row["file"], where + ".file")
    for k in STRICT_BOOLS:
        need_bool(row[k], "%s.%s" % (where, k))
    for k in RECORD_BOOLS:
        need_record(row[k], "%s.%s" % (where, k))
    need_identity(row["identity_tracked"], where + ".identity_tracked")
    if row["before_found"] is not True:
        raise Deny("not_found_before", "%s: a tracked finding must have been found before" % where)
    return row


def validate_world(world):
    need_keys(world, ("timeout", "rows"), "world")
    check_timeout(world["timeout"], "world.timeout")
    rows = world["rows"]
    if type(rows) is not list:
        raise Deny("bad_type", "world.rows must be a list")
    if not rows:
        raise Deny("empty", "world has no rows")
    if len(rows) > MAX_ROWS:
        raise Deny("too_many", "world.rows has more than %d rows" % MAX_ROWS)
    ids = set()
    for i, row in enumerate(rows):
        check_row(row, "world.rows[%d]" % i)
        if row["finding_id"] in ids:
            raise Deny("duplicate_id", "finding_id %s repeats" % row["finding_id"])
        ids.add(row["finding_id"])
    return world


def validate_declared(declared):
    need_keys(declared, ("rows",), "declared")
    rows = declared["rows"]
    if type(rows) is not list:
        raise Deny("bad_type", "declared.rows must be a list")
    out = []
    for i, row in enumerate(rows):
        w = "declared.rows[%d]" % i
        need_keys(row, ("finding_id", "arm_a", "arm_b", "arm_b_reason"), w)
        need_text(row["finding_id"], w + ".finding_id")
        for k in ("arm_a", "arm_b", "arm_b_reason"):
            if type(row[k]) is not str:
                raise Deny("bad_type", "%s.%s must be a str" % (w, k))
        if row["arm_a"] not in ARM_A_VERDICTS or row["arm_b"] not in ARM_B_VERDICTS:
            raise Deny("bad_verdict", "%s has an unknown verdict" % w)
        if row["arm_b_reason"] not in REASONS:
            raise Deny("bad_reason", "%s.arm_b_reason is unknown" % w)
        out.append((row["finding_id"], row["arm_a"], row["arm_b"], row["arm_b_reason"]))
    return out


# ---------------------------------------------------------------------- arms

def arm_a(row):
    """Absent from the after-report means closed."""
    if row["after_report_lists"]:
        return OPEN, "still_listed"
    return CLOSED, "absent_from_report"


def arm_b(row):
    """Close only on complete records; never reads source_says_fixed."""
    if row["after_report_lists"]:
        return OPEN, "still_listed"
    if row["file_selected"] is not True:
        return HOLD, "selection_unproven"
    if row["scan_completed"] is not True:
        return HOLD, "completion_unproven"
    if row["display_filter_hides"] is not False:
        return HOLD, "display_unproven"
    ident = row["identity_tracked"]
    if ident == PRESENT:
        return REOPEN, "identity_still_present"
    if ident != GONE:
        return HOLD, "identity_unproven"
    return CLOSED, "evidence_complete"


def observe(world):
    rows = []
    for row in world["rows"]:
        a, b = arm_a(row), arm_b(row)
        rows.append((row["finding_id"], a[0], b[0], b[1]))
    return rows


def compare_tables(observed, declared):
    """Row-by-row compare, in order; a swap with equal counts still differs."""
    problems = []
    for i in range(max(len(observed), len(declared))):
        o = observed[i] if i < len(observed) else None
        d = declared[i] if i < len(declared) else None
        if o != d:
            problems.append("row %d: observed %s, declared %s" % (i + 1, o, d))
    return problems


# ---------------------------------------------------------------- file inputs

def parse_json_bytes(data, where):
    if data[:3] == b"\xef\xbb\xbf":
        raise Deny("bad_bom", "%s starts with a byte order mark" % where)
    if b"\r" in data:
        raise Deny("bad_cr", "%s contains a carriage return" % where)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_encoding", "%s is not UTF-8" % where)

    def no_constant(name):
        raise Deny("non_finite", "%s contains %s" % (where, name))

    def no_float(text_value):
        raise Deny("bad_type", "%s contains the number %s; no field takes a float" % (where, text_value))

    def pairs_hook(items):
        seen = {}
        for k, v in items:
            if k in seen:
                raise Deny("duplicate_key", "%s repeats the key %s" % (where, k))
            seen[k] = v
        return seen

    try:
        obj = json.loads(text, parse_constant=no_constant, parse_float=no_float,
                         object_pairs_hook=pairs_hook)
    except ValueError:
        raise Deny("bad_json", "%s is not valid JSON" % where)
    stack = [(obj, 1)]
    while stack:
        node, depth = stack.pop()
        if depth > MAX_JSON_DEPTH:
            raise Deny("too_deep", "%s nests deeper than %d" % (where, MAX_JSON_DEPTH))
        if type(node) is dict:
            stack.extend((v, depth + 1) for v in node.values())
        elif type(node) is list:
            stack.extend((v, depth + 1) for v in node)
    return obj


def read_pins(data):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_pins", "pins.txt is not UTF-8")
    pins = {}
    for line in text.split("\n"):
        if not line:
            continue
        parts = line.split("  ")
        if len(parts) != 3 or len(parts[0]) != 64 or not parts[1].isdigit():
            raise Deny("bad_pins", "pins.txt lines are sha256, size and name separated by two spaces")
        if parts[2] in pins or parts[2] not in PINNED:
            raise Deny("bad_pins", "pins.txt names %s twice or names an unknown file" % parts[2])
        pins[parts[2]] = (parts[0], int(parts[1]))
    return pins


def read_case(case_dir):
    def read(name):
        try:
            with open(os.path.join(case_dir, name), "rb") as fh:
                return fh.read(MAX_BYTES + 1)
        except OSError:
            raise Deny("missing_file", "%s cannot be read" % name)

    pins = read_pins(read("pins.txt"))
    loaded = {}
    for name in PINNED:
        if name not in pins:
            raise Deny("unpinned", "%s has no pin" % name)
        data = read(name)
        if len(data) > MAX_BYTES:
            raise Deny("too_large", "%s is over %d bytes" % (name, MAX_BYTES))
        sha, size = pins[name]
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
            raise Deny("pin_mismatch", "%s does not match its pin" % name)
        loaded[name] = parse_json_bytes(data, name)
    return validate_world(loaded["world.json"]), validate_declared(loaded["declared.json"])


def render(world, observed, problems):
    fixed = {}
    for row in world["rows"]:
        fixed[row["finding_id"]] = row["source_says_fixed"]
    out = ["# Verdicts", "",
           "TIMEOUT seconds=%d on_expiry=%s; HOLD means needs independent source check" % (
               TIMEOUT["seconds"], TIMEOUT["on_expiry"]), "",
           "| finding_id | arm A | arm B | arm B reason | source (authored truth) |",
           "|---|---|---|---|---|"]
    for fid, a, b, reason in observed:
        out.append("| %s | %s | %s | %s | %s |" % (
            fid, a, b, reason, "fixed" if fixed.get(fid) is True else "unchanged"))
    a_closed = sum(1 for r in observed if r[1] == CLOSED)
    b_closed = sum(1 for r in observed if r[2] == CLOSED)
    b_hold = sum(1 for r in observed if r[2] == HOLD)
    a_wrong = sum(1 for r in observed if r[1] == CLOSED and fixed.get(r[0]) is not True)
    b_wrong = sum(1 for r in observed if r[2] == CLOSED and fixed.get(r[0]) is not True)
    out += ["", "rows %d; arm A CLOSED %d; arm B CLOSED %d; arm B HOLD %d" % (
        len(observed), a_closed, b_closed, b_hold),
        "CLOSED while source unchanged: arm A %d; arm B %d" % (a_wrong, b_wrong)]
    out.append("declared table: %s" % ("match" if not problems else "MISMATCH"))
    out += ["- " + p for p in problems]
    return "\n".join(out) + "\n"


def run(case_dir):
    check_timeout(TIMEOUT)
    world, declared = read_case(case_dir)
    observed = observe(world)
    problems = compare_tables(observed, declared)
    return render(world, observed, problems), (0 if not problems else 1)


def main(argv):
    if len(argv) != 2 or argv[0] != "--case":
        sys.stderr.write("DENY usage: closure_gate.py --case DIR\n")
        return 2
    try:
        text, code = run(argv[1])
    except Deny as exc:
        detail = " ".join(str(exc.detail).split())
        sys.stderr.write("DENY %s: %s\n" % (exc.code, detail))
        return 2
    sys.stdout.write(text)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
