"""Handoff finality gate: a stop request or one completion is not a safe handoff
while earlier operations can still reach the resource.

Clean-room method transfer from arXiv 2612.04862v1 (CC BY 4.0). No code, data or
text beyond the title is taken from the paper. Stdlib only, no network.

Usage: python3 -B finality_gate.py CASES.json DECLARED.json
Exit 0: observed table equals the declared table row by row, in order.
Exit 1: mismatch. Exit 2: DENY (empty stdout, one stderr line `DENY <code>: <detail>`).
"""

import json
import re
import sys
import time

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
ON_EXPIRY_ACCEPTED = ("DENY",)
MAX_BYTES = 16384
KEYS = ("stop_retires_queued", "completion_retires_callbacks",
        "completion_retires_copybacks", "barrier_retires_all")
OP_EVENTS = ("submit", "complete", "callback_queued", "callback_done",
             "copyback_deferred", "copyback_done")
BARE_EVENTS = ("stop_requested", "barrier")
EVENT_RE = re.compile(r"\A([a-z_]+)(?:\(([a-z][a-z0-9_]{0,15})\))?\Z")
NAME_RE = re.compile(r"\A[a-z][a-z0-9_]{0,15}\Z")
CASE_KEYS = ("id", "provider", "events")
ROW_LEN = 6
NEEDS = {"callback_done": "callback_queued", "copyback_done": "copyback_deferred"}


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code, detail)
        self.code = code
        self.detail = detail


# ---------------------------------------------------------------- loading

def reject_constant(name):
    raise Deny("bad_json", "non-finite number %s" % name)


def unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise Deny("bad_json", "duplicate key %r" % key)
        out[key] = value
    return out


def load_json_bytes(raw, label):
    if len(raw) > MAX_BYTES:
        raise Deny("bad_input", "oversized: %s is %d bytes, limit %d" % (label, len(raw), MAX_BYTES))
    if raw.startswith(b"\xef\xbb\xbf"):
        raise Deny("bad_input", "bom: %s starts with a byte order mark" % label)
    if b"\r" in raw:
        raise Deny("bad_input", "cr: %s contains a carriage return" % label)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_json", "%s is not UTF-8" % label)
    try:
        return json.loads(text, parse_constant=reject_constant, object_pairs_hook=unique_pairs)
    except ValueError as exc:
        raise Deny("bad_json", "%s: %s" % (label, str(exc).splitlines()[0]))


def read_file(path, label):
    try:
        with open(path, "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
    except OSError:
        raise Deny("missing_input", "cannot read %s" % label)
    return load_json_bytes(raw, label)


def check_timeout(doc, label):
    cfg = doc.get("TIMEOUT")
    if not isinstance(cfg, dict) or sorted(cfg) != ["on_expiry", "seconds"]:
        raise Deny("bad_timeout", "%s TIMEOUT must be {\"seconds\":300,\"on_expiry\":\"DENY\"}" % label)
    if type(cfg["seconds"]) is not int or cfg["seconds"] != TIMEOUT["seconds"]:
        raise Deny("bad_timeout", "%s TIMEOUT seconds must be 300" % label)
    if cfg["on_expiry"] not in ON_EXPIRY_ACCEPTED:
        raise Deny("bad_timeout", "%s on_expiry must be DENY" % label)


def check_keys(obj, want, label):
    if not isinstance(obj, dict):
        raise Deny("bad_input", "bad_type: %s must be an object" % label)
    for key in obj:
        if key not in want:
            raise Deny("bad_input", "unknown_key: %s has key %r" % (label, key))
    for key in want:
        if key not in obj:
            raise Deny("bad_input", "missing_key: %s lacks %r" % (label, key))


def load_providers(raw):
    if not isinstance(raw, dict) or not raw:
        raise Deny("bad_input", "bad_type: providers must be a non-empty object")
    out = {}
    for name, table in raw.items():
        if not NAME_RE.match(name):
            raise Deny("bad_input", "bad_name: provider %r" % name)
        if not isinstance(table, dict):
            raise Deny("bad_input", "bad_type: provider %s must be an object" % name)
        for key, value in table.items():
            if key not in KEYS:
                raise Deny("bad_input", "unknown_key: provider %s has key %r" % (name, key))
            if type(value) is not bool:
                raise Deny("bad_input", "guarantee_not_bool: %s.%s is %s, not JSON true/false"
                           % (name, key, json.dumps(value)))
        out[name] = dict(table)
    return out


def parse_events(raw, case_id):
    if not isinstance(raw, list) or not raw:
        raise Deny("bad_input", "bad_type: %s events must be a non-empty list" % case_id)
    seen = set()
    events = []
    handoffs = 0
    for item in raw:
        if not isinstance(item, str):
            raise Deny("bad_input", "bad_type: %s event %s is not a string" % (case_id, json.dumps(item)))
        match = EVENT_RE.match(item)
        kind, arg = (match.group(1), match.group(2)) if match else (None, None)
        if kind in BARE_EVENTS and arg is None:
            pass
        elif kind == "handoff" and arg is not None:
            handoffs += 1
            if handoffs > 1:
                raise Deny("bad_input", "duplicate_handoff: %s has a second handoff" % case_id)
        elif kind in OP_EVENTS and arg is not None:
            if (kind, arg) in seen:
                raise Deny("bad_input", "duplicate_event: %s repeats %s" % (case_id, item))
            if kind != "submit" and ("submit", arg) not in seen:
                variant = "complete_before_submit" if kind == "complete" else "event_before_submit"
                raise Deny("bad_input", "%s: %s has %s before submit(%s)" % (variant, case_id, item, arg))
            if kind in NEEDS and (NEEDS[kind], arg) not in seen:
                raise Deny("bad_input", "done_before_queued: %s has %s first" % (case_id, item))
            seen.add((kind, arg))
        else:
            raise Deny("bad_input", "unknown_event: %s has %s" % (case_id, json.dumps(item)))
        events.append((kind, arg))
    if handoffs == 0:
        raise Deny("bad_input", "missing_handoff: %s has no handoff" % case_id)
    return events


def load_cases(doc):
    check_keys(doc, ("TIMEOUT", "providers", "cases"), "cases file")
    check_timeout(doc, "cases file")
    providers = load_providers(doc["providers"])
    if not isinstance(doc["cases"], list) or not doc["cases"]:
        raise Deny("bad_input", "bad_type: cases must be a non-empty list")
    cases, ids = [], set()
    for case in doc["cases"]:
        check_keys(case, CASE_KEYS, "case")
        cid = case["id"]
        if not isinstance(cid, str) or not NAME_RE.match(cid):
            raise Deny("bad_input", "bad_name: case id %s" % json.dumps(cid))
        if cid in ids:
            raise Deny("bad_input", "duplicate_id: %s" % cid)
        ids.add(cid)
        if case["provider"] not in providers:
            raise Deny("bad_input", "unknown_provider: %s uses %s" % (cid, json.dumps(case["provider"])))
        cases.append((cid, providers[case["provider"]], parse_events(case["events"], cid)))
    return cases


def load_declared(doc):
    check_keys(doc, ("TIMEOUT", "rows"), "declared file")
    check_timeout(doc, "declared file")
    rows = doc["rows"]
    if not isinstance(rows, list):
        raise Deny("bad_input", "bad_type: rows must be a list")
    for row in rows:
        if not isinstance(row, list) or len(row) != ROW_LEN or not all(isinstance(c, str) for c in row):
            raise Deny("bad_input", "row_shape: each row is %d strings" % ROW_LEN)
    return [tuple(r) for r in rows]


# ---------------------------------------------------------------- arms

def handoff_index(events):
    for i, (kind, _arg) in enumerate(events):
        if kind == "handoff":
            return i
    raise Deny("bad_input", "missing_handoff")


def arm_a(events, provider):
    """Signal only: a stop request or one completion before the handoff passes."""
    for kind, _arg in events:
        if kind == "handoff":
            break
        if kind in ("stop_requested", "complete"):
            return ("PASS", "signalled")
    return ("FAIL", "no_signal")


def guarantee(provider, key):
    """Declared value, or None when the provider leaves the key undeclared."""
    return provider.get(key)


def later_marks(window, created, provider, stop_counts):
    marks = []
    for i, (kind, _arg) in enumerate(window):
        if i <= created:
            continue
        if kind == "barrier":
            marks.append(guarantee(provider, "barrier_retires_all"))
        elif kind == "stop_requested" and stop_counts:
            marks.append(guarantee(provider, "stop_retires_queued"))
    return marks


def op_parts(op, window, provider):
    """(part, done, marks) for every part of op that exists before the handoff."""
    idx = {kind: i for i, (kind, arg) in enumerate(window) if arg == op and kind in OP_EVENTS}
    done = "complete" in idx
    parts = [("exec", done, later_marks(window, idx.get("submit", -1), provider, True))]
    if "callback_queued" in idx:
        marks = later_marks(window, idx["callback_queued"], provider, False)
        if done:
            marks.append(guarantee(provider, "completion_retires_callbacks"))
        parts.append(("callback", "callback_done" in idx, marks))
    if "copyback_deferred" in idx:
        marks = later_marks(window, idx["copyback_deferred"], provider, False)
        if done:
            marks.append(guarantee(provider, "completion_retires_copybacks"))
        parts.append(("copyback", "copyback_done" in idx, marks))
    return parts


def arm_b(events, provider):
    """Authority-set finality: replay the previous owner's set at the handoff."""
    cut = handoff_index(events)
    window = events[:cut]
    owned = [arg for kind, arg in window if kind == "submit"]
    unretired, unknown = [], []
    for op in owned:
        states = []
        for _part, done, marks in op_parts(op, window, provider):
            if done or True in marks:
                states.append("retired")
            elif None in marks:
                states.append("unknown")
            else:
                states.append("open")
        if "open" in states:
            unretired.append(op)
        elif "unknown" in states:
            unknown.append(op)
    if unretired:
        return ("FAIL", "false_finality", ",".join(unretired))
    if unknown:
        return ("ESCALATE", "guarantee_unknown", ",".join(unknown))
    return ("PASS", "retired", "-")


def observe(cases):
    rows = []
    for cid, provider, events in cases:
        a = arm_a(events, provider)
        b = arm_b(events, provider)
        rows.append((cid, a[0], a[1], b[0], b[1], b[2]))
    return rows


# ---------------------------------------------------------------- gate

def compare(observed, declared):
    problems = []
    if observed != declared:
        for i in range(max(len(observed), len(declared))):
            got = observed[i] if i < len(observed) else None
            want = declared[i] if i < len(declared) else None
            if got != want:
                problems.append("MISMATCH row %d: observed %s declared %s" % (
                    i + 1, " ".join(got) if got else "(none)", " ".join(want) if want else "(none)"))
    return problems


def render(rows):
    lines = ["%-10s %-20s %-29s %s" % ("case", "arm_a", "arm_b", "ops")]
    for cid, av, ar, bv, br, ops in rows:
        lines.append("%-10s %-20s %-29s %s" % (cid, av + " " + ar, bv + " " + br, ops))
    return lines


def run(argv, out, err, clock=time.monotonic):
    start = clock()
    try:
        if TIMEOUT["on_expiry"] not in ON_EXPIRY_ACCEPTED:
            raise Deny("bad_timeout", "gate on_expiry must be DENY")
        if len(argv) != 2:
            raise Deny("missing_input", "usage: finality_gate.py CASES.json DECLARED.json")
        cases = load_cases(read_file(argv[0], "cases file"))
        declared = load_declared(read_file(argv[1], "declared file"))
        observed = observe(cases)
        problems = compare(observed, declared)
        if clock() - start > TIMEOUT["seconds"]:
            raise Deny("timeout", "gate exceeded %d s; on_expiry DENY" % TIMEOUT["seconds"])
    except Deny as exc:
        err.write("DENY %s: %s\n" % (exc.code, exc.detail))
        return 2
    lines = render(observed)
    lines.extend(problems)
    lines.append("table equals declared.json (%d rows)" % len(observed) if not problems
                 else "table differs from declared.json (%d problems)" % len(problems))
    out.write("\n".join(lines) + "\n")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], sys.stdout, sys.stderr))
