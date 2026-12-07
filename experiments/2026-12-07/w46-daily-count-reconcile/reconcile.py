"""Does an issue's area table add up to the stories it printed, under its own counting rules?

File in, file out, stdlib only, no network. `python3 -B reconcile.py ISSUE.json DECLARED.json`.

ISSUE.json    {"issue": int, "rows": [{"area", "count" (int or null), "record"}], "blocks": [{"heading"}]}
DECLARED.json {"crosslist_phrases": [...], "note_prefixes": [...], "notes_counted": true | false | "undeclared",
               "on_unmeasured": "HOLD", "TIMEOUT": {"seconds": 60, "on_expiry": "DENY"}}

Counting: table = sum of row counts; cross-listed = sum of the counts of rows whose record contains a declared
crosslist phrase (those rows are printed once but counted twice); a block is a note when its heading, after
HTML entity decoding, starts with a declared note prefix (ASCII apostrophe only); stories = blocks - notes.
difference = (stories, plus notes when notes_counted is true) - (table - cross-listed), in stories.

Verdicts (stdout, one line) and exits:
  RECONCILED                         0   difference is 0
  HOLD note_convention_undeclared    1   notes_counted is "undeclared", there are notes, and |difference| = notes
  ESCALATE unexplained_difference    1   any other difference; never auto-fixed
  SAFE_FALLBACK not_measured         0   a count is null or there is no table; printed, never reported as reconciled
  DENY <code>: <detail>              2   bad input; empty stdout, exactly one stderr line
DENY is the only accepted on_expiry value. on_unmeasured must be HOLD: an unmeasured issue is held out of any
reconciled claim.
"""

import html
import json
import signal
import sys

TIMEOUT = {"seconds": 60, "on_expiry": "DENY"}
MAX_BYTES = 65536
MAX_ITEMS = 64

RECONCILED = "RECONCILED"
HOLD = "HOLD note_convention_undeclared"
ESCALATE = "ESCALATE unexplained_difference"
SAFE_FALLBACK = "SAFE_FALLBACK not_measured"
UNDECLARED = "undeclared"
ON_UNMEASURED = "HOLD"


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code, detail)
        self.code = code
        self.detail = " ".join(str(detail).split())


def reject_constant(name):
    raise ValueError("constant " + name)


def no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate key " + key)
        out[key] = value
    return out


def load_json(path):
    try:
        with open(path, "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
    except OSError:
        raise Deny("missing_input", "cannot read %s" % path.replace("\\", "/").split("/")[-1])
    if len(raw) > MAX_BYTES:
        raise Deny("oversized", "input over %d bytes" % MAX_BYTES)
    if raw.startswith(b"\xef\xbb\xbf"):
        raise Deny("bad_bytes", "byte order mark")
    if b"\r" in raw:
        raise Deny("bad_bytes", "carriage return")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_json", "not UTF-8")
    try:
        return json.loads(text, parse_constant=reject_constant, object_pairs_hook=no_duplicates)
    except json.JSONDecodeError as exc:
        raise Deny("bad_json", "not valid JSON (line %d, column %d)" % (exc.lineno, exc.colno))
    except ValueError as exc:
        raise Deny("bad_json", str(exc)[:80])


def check_keys(obj, required, where):
    if type(obj) is not dict:
        raise Deny("bad_type", "%s must be an object" % where)
    for key in obj:
        if key not in required:
            raise Deny("unknown_key", "%s has unknown key %s" % (where, key))
    for key in required:
        if key not in obj:
            raise Deny("missing_key", "%s lacks key %s" % (where, key))


def check_text(value, where):
    if type(value) is not str or not value.strip() or len(value) > 200 or "\n" in value:
        raise Deny("bad_value", "%s must be a short non-empty one-line string" % where)
    return value


def load_issue(path):
    doc = load_json(path)
    check_keys(doc, ("issue", "rows", "blocks"), "issue file")
    if type(doc["issue"]) is not int or doc["issue"] < 1:
        raise Deny("bad_type", "issue must be a positive integer")
    if type(doc["rows"]) is not list or type(doc["blocks"]) is not list:
        raise Deny("bad_type", "rows and blocks must be lists")
    if len(doc["rows"]) > MAX_ITEMS or len(doc["blocks"]) > MAX_ITEMS:
        raise Deny("bad_value", "more than %d rows or blocks" % MAX_ITEMS)
    rows, areas = [], set()
    for i, row in enumerate(doc["rows"]):
        where = "row %d" % i
        check_keys(row, ("area", "count", "record"), where)
        area = check_text(row["area"], where + " area")
        if area in areas:
            raise Deny("duplicate_area", "area %s repeats" % area)
        areas.add(area)
        count = row["count"]
        if count is not None:
            if type(count) is not int:
                raise Deny("bad_count", "%s count must be an integer or null" % where)
            if count < 0:
                raise Deny("bad_count", "%s count is negative" % where)
        if type(row["record"]) is not str or len(row["record"]) > 400 or "\n" in row["record"]:
            raise Deny("bad_value", "%s record must be a short one-line string" % where)
        rows.append({"area": area, "count": count, "record": row["record"]})
    blocks = []
    for i, block in enumerate(doc["blocks"]):
        check_keys(block, ("heading",), "block %d" % i)
        blocks.append({"heading": check_text(block["heading"], "block %d heading" % i)})
    return {"issue": doc["issue"], "rows": rows, "blocks": blocks}


def check_phrases(value, where, ascii_only):
    if type(value) is not list or len(value) > MAX_ITEMS:
        raise Deny("bad_type", "%s must be a short list" % where)
    out = []
    for item in value:
        check_text(item, where + " item")
        if ascii_only and not item.isascii():
            raise Deny("bad_value", "%s item must be ASCII (apostrophe is the ASCII one)" % where)
        out.append(item)
    return out


def load_declared(path):
    doc = load_json(path)
    check_keys(doc, ("crosslist_phrases", "note_prefixes", "notes_counted", "on_unmeasured", "TIMEOUT"),
               "declared file")
    if doc["TIMEOUT"] != TIMEOUT or type(doc["TIMEOUT"].get("seconds")) is not int:
        raise Deny("bad_timeout", "TIMEOUT must be exactly {\"seconds\":60,\"on_expiry\":\"DENY\"}")
    if doc["on_unmeasured"] != ON_UNMEASURED:
        raise Deny("bad_on_unmeasured", "on_unmeasured must be HOLD")
    notes = doc["notes_counted"]
    if not (notes is True or notes is False or notes == UNDECLARED):
        raise Deny("bad_notes_counted", "notes_counted must be true, false or \"undeclared\"")
    return {"crosslist_phrases": check_phrases(doc["crosslist_phrases"], "crosslist_phrases", False),
            "note_prefixes": check_phrases(doc["note_prefixes"], "note_prefixes", True),
            "notes_counted": notes}


def is_note(heading, prefixes):
    text = html.unescape(heading).strip()
    for prefix in prefixes:
        if text.startswith(prefix):
            return True
    return False


def measure(issue, declared):
    """Return the numbers and the verdict for one issue. Pure function."""
    notes = sum(1 for b in issue["blocks"] if is_note(b["heading"], declared["note_prefixes"]))
    stories = len(issue["blocks"]) - notes
    counts = [r["count"] for r in issue["rows"]]
    if not issue["rows"] or any(c is None for c in counts):
        return {"issue": issue["issue"], "table": None, "cross": None, "stories": stories,
                "notes": notes, "difference": None, "verdict": SAFE_FALLBACK, "exit": 0}
    table = sum(counts)
    cross = sum(r["count"] for r in issue["rows"]
                if any(p in r["record"] for p in declared["crosslist_phrases"]))
    expected = stories + (notes if declared["notes_counted"] is True else 0)
    difference = expected - (table - cross)
    if difference == 0:
        verdict, code = RECONCILED, 0
    elif declared["notes_counted"] == UNDECLARED and notes > 0 and abs(difference) == notes:
        verdict, code = HOLD, 1
    else:
        verdict, code = ESCALATE, 1
    return {"issue": issue["issue"], "table": table, "cross": cross, "stories": stories,
            "notes": notes, "difference": difference, "verdict": verdict, "exit": code}


def fmt(value):
    return "n/a" if value is None else str(value)


def render(m):
    line = "issue=%d table=%s cross_listed=%s stories=%d notes=%d difference=%s story verdict=%s" % (
        m["issue"], fmt(m["table"]), fmt(m["cross"]), m["stories"], m["notes"], fmt(m["difference"]), m["verdict"])
    if m["verdict"] == SAFE_FALLBACK:
        line += " on_unmeasured=" + ON_UNMEASURED
    return line + "\n"


def on_alarm(signum, frame):
    raise Deny("timeout", "ran past %d seconds; on_expiry DENY" % TIMEOUT["seconds"])


def main(argv, out, err):
    if len(argv) != 2:
        err.write("DENY missing_input: need ISSUE.json DECLARED.json\n")
        return 2
    try:
        signal.signal(signal.SIGALRM, on_alarm)
        signal.alarm(TIMEOUT["seconds"])
        issue = load_issue(argv[0])
        declared = load_declared(argv[1])
        result = measure(issue, declared)
    except Deny as exc:
        err.write("DENY %s: %s\n" % (exc.code, exc.detail))
        return 2
    finally:
        signal.alarm(0)
    out.write(render(result))
    return result["exit"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr))
