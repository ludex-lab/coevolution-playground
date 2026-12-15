"""w52-cot-evidence-licensor: a clean-room toy licensor for chain-of-thought oversight claims.

Usage:  python3 -B licensor.py statement.json

Exit 0 = HEALTHY; 1 = HOLD or ESCALATE (the first stdout token says which);
2 = DENY (empty stdout and exactly one stderr line "DENY <code>: <detail>").

The tool checks the internal consistency of a declared evidence chain. It does
not judge whether any caller-provided label is true (see README, KNOWN LIMIT).
The licensing rule is the paper's (arXiv 2611.01620, CC BY 4.0); the property
map, evidence kinds, tier rules, use_kind list and CLI schema are this toy's.
"""

import json
import re
import sys

SCHEMA_ID = "w52-licensing-statement/1"
MAX_BYTES = 65536
MAX_DEPTH = 6
MAX_INT_DIGITS = 30
MAX_TEXT = 120
ID_RE = re.compile(r"[A-Za-z0-9_.-]{1,40}")
TIMEOUT = {"seconds": 30, "on_expiry": "DENY"}  # declared only; this toy runs no clock

ITEMS = ("disclosure", "model->trace", "trace->output", "artifact->monitor", "localization")
STATUSES = ("supported", "unsupported", "assumed")
TIERS = ("I", "II", "III", "IV")
KINDS = ("availability", "representation", "causal", "intervention", "monitor_accuracy", "trace_edit")
LABELS = ("not_licensed", "conditionally_licensed", "licensed")  # weakest first

# Toy property map (ours, not the paper's): property -> the evidence item it needs.
PROPERTY_ITEM = {
    "reasoning_visibility": "disclosure",
    "mechanistic_faithfulness": "model->trace",
    "behavioral_monitorability": "artifact->monitor",
    "mechanistic_localizability": "localization",
    "trace_output_dependence": "trace->output",
}
# Closed use_kind enum -> the properties a conclusion of that use must declare.
USE_KINDS = {
    "show_trace": ("reasoning_visibility",),
    "explain_decision": ("reasoning_visibility", "mechanistic_faithfulness"),
    "flag_with_monitor": ("behavioral_monitorability",),
    "edit_mechanism": ("mechanistic_localizability",),
    "trace_depends_on_output": ("trace_output_dependence",),
}
# Evidence kinds a "supported" entry of each item must list.
ITEM_KINDS = {
    "disclosure": ("availability",),
    "model->trace": ("representation", "causal"),
    "trace->output": ("trace_edit",),
    "artifact->monitor": ("monitor_accuracy",),
    "localization": ("intervention",),
}
TIER_I_ITEMS = ("model->trace", "localization")
MATCHED_TIER_ITEMS = ("disclosure", "artifact->monitor")
CAPS = {"evidence": 32, "conclusions": 32, "requires": 16, "properties": 5, "kinds": 6}

TOP_KEYS = ("schema", "context", "scope", "evidence", "conclusions", "on_unmeasured", "on_expiry")
EVIDENCE_KEYS = ("id", "item", "status", "tier", "kinds")
EVIDENCE_OPTIONAL = ("how_to_test", "monitor")
MONITOR_KEYS = ("class", "baseline", "heldout", "n_heldout", "correct", "baseline_correct")
CONCLUSION_KEYS = ("id", "use", "use_kind", "tier", "properties", "requires", "declared")

DENY_CODES = (
    "input_too_large", "bom_rejected", "bad_utf8", "too_deep", "bad_json", "duplicate_key",
    "bad_schema", "unknown_key", "missing_field", "bad_type", "bad_enum", "duplicate_id",
    "unknown_ref", "bad_count", "empty_list", "duplicate_requires", "bad_on_unmeasured",
    "bad_on_expiry", "missing_file",
)
SEVERITY = {
    "insufficient_evidence_kind": "ESCALATE",
    "missing_declared_property": "ESCALATE",
    "missing_required_link": "ESCALATE",
    "monitor_contradicts_assumed": "ESCALATE",
    "monitor_not_above_baseline": "ESCALATE",
    "monitor_spec_incomplete": "ESCALATE",
    "overclaim": "ESCALATE",
    "tier_mismatch": "ESCALATE",
    "assumed_without_test_plan": "HOLD",
    "not_fully_licensed": "HOLD",
    "underclaim": "HOLD",
    "unmapped_property": "HOLD",
}
FINDING_CODES = tuple(sorted(SEVERITY))
SEVERITY_RANK = {"ESCALATE": 0, "HOLD": 1}
RENDER = {"supported": "supported", "assumed": "assumed", "unsupported": "not shown"}


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code)
        self.code = code
        self.detail = detail


def esc(text):
    """The single output escaper: every record it touches stays one ASCII line."""
    out = []
    for ch in text:
        o = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif 0x20 <= o < 0x7F:
            out.append(ch)
        elif o < 0x100:
            out.append("\\x%02x" % o)
        elif o < 0x10000:
            out.append("\\u%04x" % o)
        else:
            out.append("\\U%08x" % o)
    return "".join(out)


def scan_depth(text):
    """Peak nesting of [ and { outside string literals (escape-aware); stops early past the cap."""
    depth = 0
    peak = 0
    in_str = False
    escaped = False
    for ch in text:
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "[" or ch == "{":
            depth += 1
            if depth > peak:
                peak = depth
            if depth > MAX_DEPTH:
                return depth
        elif ch == "]" or ch == "}":
            depth -= 1
    return peak


class _RepeatedKey(Exception):
    pass


class _BadConstant(Exception):
    pass


class _FloatToken(object):
    """Stands in for any JSON number with a fraction or exponent; never passes a type check."""
    __slots__ = ("text",)

    def __init__(self, text):
        self.text = text


def _pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise _RepeatedKey(key)
        obj[key] = value
    return obj


def _parse_int(text):
    if len(text.lstrip("-")) > MAX_INT_DIGITS:
        raise ValueError("integer longer than 30 digits")
    return int(text)


def _parse_constant(text):
    raise _BadConstant(text)


def parse(raw):
    if len(raw) > MAX_BYTES:
        raise Deny("input_too_large", "%d bytes is over the 65536 byte cap" % len(raw))
    if raw[:3] == b"\xef\xbb\xbf":
        raise Deny("bom_rejected", "a UTF-8 byte order mark is rejected, not stripped")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as err:
        raise Deny("bad_utf8", "invalid UTF-8 at byte %d" % err.start)
    if scan_depth(text) > MAX_DEPTH:
        raise Deny("too_deep", "nesting deeper than 6 outside strings")
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_int=_parse_int,
                          parse_float=_FloatToken, parse_constant=_parse_constant)
    except _RepeatedKey as err:
        raise Deny("duplicate_key", 'key "%s" appears twice in one object' % err.args[0])
    except _BadConstant as err:
        raise Deny("bad_json", "non-standard constant %s" % err.args[0])
    except json.JSONDecodeError as err:
        raise Deny("bad_json", "line %d column %d: %s" % (err.lineno, err.colno, err.msg))
    except (ValueError, RecursionError, OverflowError, MemoryError) as err:
        raise Deny("bad_json", "%s while reading numbers or nesting" % type(err).__name__)


def _need_obj(v, where):
    if type(v) is not dict:
        raise Deny("bad_type", where + " must be an object")
    return v


def _need_str(v, where):
    if type(v) is not str:
        raise Deny("bad_type", where + " must be a string")
    if len(v) > MAX_TEXT:
        raise Deny("bad_schema", where + " is longer than 120 characters")
    return v


def _need_text(v, where):
    _need_str(v, where)
    if not v.strip():
        raise Deny("bad_schema", where + " must not be empty")
    return v


def _need_int(v, where):
    if type(v) is not int:
        raise Deny("bad_type", where + " must be an integer")
    return v


def _need_bool(v, where):
    if type(v) is not bool:
        raise Deny("bad_type", where + " must be true or false")
    return v


def _need_list(v, where, low, high):
    if type(v) is not list:
        raise Deny("bad_type", where + " must be a list")
    if len(v) < low:
        raise Deny("empty_list", where + " must not be empty")
    if len(v) > high:
        raise Deny("bad_schema", "%s has more than %d entries" % (where, high))
    return v


def _need_id(v, where):
    if type(v) is not str:
        raise Deny("bad_type", where + " must be a string")
    if not ID_RE.fullmatch(v):
        raise Deny("bad_schema", '%s "%s" does not match [A-Za-z0-9_.-]{1,40}' % (where, v))
    return v


def _need_enum(v, choices, where):
    if type(v) is not str:
        raise Deny("bad_type", where + " must be a string")
    if v not in choices:
        raise Deny("bad_enum", '%s has unknown value "%s"' % (where, v))
    return v


def _check_keys(obj, required, optional, where):
    extra = sorted(k for k in obj if k not in required and k not in optional)
    if extra:
        raise Deny("unknown_key", '%s has unknown key "%s"' % (where, extra[0]))
    for key in required:
        if key not in obj:
            raise Deny("missing_field", '%s is missing "%s"' % (where, key))


def _validate_monitor(m, where):
    _need_obj(m, where)
    _check_keys(m, MONITOR_KEYS, (), where)
    _need_str(m["class"], where + ".class")
    _need_str(m["baseline"], where + ".baseline")
    _need_bool(m["heldout"], where + ".heldout")
    for key in ("n_heldout", "correct", "baseline_correct"):
        _need_int(m[key], where + "." + key)
    if min(m["n_heldout"], m["correct"], m["baseline_correct"]) < 0:
        raise Deny("bad_count", where + " counts must not be negative")
    if m["n_heldout"] == 0:
        raise Deny("bad_count", where + ".n_heldout must be at least 1")
    if m["correct"] > m["n_heldout"] or m["baseline_correct"] > m["n_heldout"]:
        raise Deny("bad_count", where + " counts must not exceed n_heldout")


def _validate_evidence(e, where, seen):
    _need_obj(e, where)
    _check_keys(e, EVIDENCE_KEYS, EVIDENCE_OPTIONAL, where)
    _need_id(e["id"], where + ".id")
    if e["id"] in seen:
        raise Deny("duplicate_id", 'id "%s" is used twice' % e["id"])
    seen.add(e["id"])
    _need_enum(e["item"], ITEMS, where + ".item")
    _need_enum(e["status"], STATUSES, where + ".status")
    _need_enum(e["tier"], TIERS, where + ".tier")
    kinds = _need_list(e["kinds"], where + ".kinds", 0, CAPS["kinds"])
    for kind in kinds:
        _need_enum(kind, KINDS, where + ".kinds")
    if len(set(kinds)) != len(kinds):
        raise Deny("bad_enum", where + ".kinds repeats a value")
    if "how_to_test" in e:
        _need_str(e["how_to_test"], where + ".how_to_test")
    if "monitor" in e:
        if e["item"] != "artifact->monitor":
            raise Deny("bad_schema", where + ".monitor is only for artifact->monitor")
        _validate_monitor(e["monitor"], where + ".monitor")
    elif e["item"] == "artifact->monitor" and e["status"] == "supported":
        raise Deny("missing_field", where + ' is a supported artifact->monitor without "monitor"')


def _validate_conclusion(c, where, seen, evidence_ids):
    _need_obj(c, where)
    _check_keys(c, CONCLUSION_KEYS, (), where)
    _need_id(c["id"], where + ".id")
    if c["id"] in seen:
        raise Deny("duplicate_id", 'id "%s" is used twice' % c["id"])
    seen.add(c["id"])
    _need_text(c["use"], where + ".use")
    _need_enum(c["use_kind"], tuple(USE_KINDS), where + ".use_kind")
    _need_enum(c["tier"], TIERS, where + ".tier")
    props = _need_list(c["properties"], where + ".properties", 1, CAPS["properties"])
    for prop in props:
        _need_id(prop, where + ".properties")
    if len(set(props)) != len(props):
        raise Deny("bad_enum", where + ".properties repeats a value")
    reqs = _need_list(c["requires"], where + ".requires", 1, CAPS["requires"])
    listed = set()
    for ref in reqs:
        _need_id(ref, where + ".requires")
        if ref in listed:
            raise Deny("duplicate_requires", '%s lists "%s" twice' % (where, ref))
        listed.add(ref)
        if ref not in evidence_ids:
            raise Deny("unknown_ref", '%s names unknown evidence "%s"' % (where, ref))
    _need_enum(c["declared"], LABELS, where + ".declared")


def validate(doc):
    if type(doc) is not dict:
        raise Deny("bad_schema", "the top level must be a JSON object")
    _check_keys(doc, TOP_KEYS, (), "statement")
    if type(doc["schema"]) is not str:
        raise Deny("bad_type", "schema must be a string")
    if doc["schema"] != SCHEMA_ID:
        raise Deny("bad_schema", 'schema must be "%s"' % SCHEMA_ID)
    _need_text(doc["context"], "context")
    _need_text(doc["scope"], "scope")
    if not (type(doc["on_unmeasured"]) is str and doc["on_unmeasured"] == "HOLD"):
        raise Deny("bad_on_unmeasured", 'on_unmeasured must be "HOLD"')
    if not (type(doc["on_expiry"]) is str and doc["on_expiry"] in ("HOLD", "DENY")):
        raise Deny("bad_on_expiry", 'on_expiry must be "HOLD" or "DENY"')
    seen = set()
    evidence = _need_list(doc["evidence"], "evidence", 1, CAPS["evidence"])
    for i, entry in enumerate(evidence):
        _validate_evidence(entry, "evidence[%d]" % i, seen)
    evidence_ids = set(e["id"] for e in evidence)
    conclusions = _need_list(doc["conclusions"], "conclusions", 1, CAPS["conclusions"])
    for i, c in enumerate(conclusions):
        _validate_conclusion(c, "conclusions[%d]" % i, seen, evidence_ids)
    return doc


def license_label(statuses):
    """The paper's rule over the effective required set."""
    if "unsupported" in statuses:
        return "not_licensed"
    if "assumed" in statuses:
        return "conditionally_licensed"
    return "licensed"


def above_baseline(m):
    return m["correct"] > m["baseline_correct"]


def tier_matches(entry, conclusion_tier):
    return entry["tier"] == conclusion_tier


def evidence_findings(e):
    """Findings intrinsic to one evidence entry; applied to every entry, referenced or not."""
    found = []
    eid = e["id"]
    if e["status"] == "supported":
        if e["item"] in TIER_I_ITEMS and e["tier"] != "I":
            found.append(("tier_mismatch", eid))
        if e["item"] in MATCHED_TIER_ITEMS and e["tier"] == "I":
            found.append(("tier_mismatch", eid))
        if not set(ITEM_KINDS[e["item"]]).issubset(e["kinds"]):
            found.append(("insufficient_evidence_kind", eid))
        if e["item"] == "artifact->monitor":
            m = e["monitor"]
            if not m["class"].strip() or not m["baseline"].strip() or m["heldout"] is not True:
                found.append(("monitor_spec_incomplete", eid))
            if not above_baseline(m):
                found.append(("monitor_not_above_baseline", eid))
    elif e["status"] == "assumed":
        if not e.get("how_to_test", "").strip():
            found.append(("assumed_without_test_plan", eid))
        m = e.get("monitor")
        if m is not None and (m["heldout"] is not True or not above_baseline(m)):
            found.append(("monitor_contradicts_assumed", eid))
    return found


def link_status(e, conclusion_tier):
    """Status of one required entry for one conclusion; a failed condition counts as unsupported."""
    if e["status"] != "supported":
        return e["status"]
    if evidence_findings(e):
        return "unsupported"
    if e["item"] in MATCHED_TIER_ITEMS and not tier_matches(e, conclusion_tier):
        return "unsupported"
    return "supported"


def finding_key(f):
    return (SEVERITY_RANK[SEVERITY[f[0]]], f[0], f[1])


def evaluate(doc):
    by_id = dict((e["id"], e) for e in doc["evidence"])
    findings = []
    for e in doc["evidence"]:
        findings.extend(evidence_findings(e))
    rows = []
    for c in doc["conclusions"]:
        cid = c["id"]
        links = []
        covered = set()
        for rid in c["requires"]:
            e = by_id[rid]
            links.append((e["item"], rid, link_status(e, c["tier"])))
            covered.add(e["item"])
            if (e["status"] == "supported" and e["item"] in MATCHED_TIER_ITEMS
                    and not tier_matches(e, c["tier"])):
                findings.append(("tier_mismatch", cid + ":" + rid))
        unmapped = False
        for prop in c["properties"]:
            item = PROPERTY_ITEM.get(prop)
            if item is None:
                unmapped = True
                findings.append(("unmapped_property", cid + ":" + prop))
            elif item not in covered:
                links.append((item, None, "unsupported"))
                findings.append(("missing_required_link", cid + ":" + item))
                covered.add(item)
        for prop in USE_KINDS[c["use_kind"]]:
            if prop not in c["properties"]:
                findings.append(("missing_declared_property", cid + ":" + prop))
        label = "not_licensed" if unmapped else license_label([s for _, _, s in links])
        computed_rank = LABELS.index(label)
        declared_rank = LABELS.index(c["declared"])
        if declared_rank > computed_rank:
            findings.append(("overclaim", cid))
        elif declared_rank < computed_rank:
            findings.append(("underclaim", cid))
        rows.append((cid, label, c["declared"], links))
    subjects = set(s for _, s in findings)
    for c, (cid, label, declared, _) in zip(doc["conclusions"], rows):
        if declared == label and label != "licensed":
            explained = (any(s == cid or s.startswith(cid + ":") for s in subjects)
                         or any(r in subjects for r in c["requires"]))
            if not explained:
                findings.append(("not_fully_licensed", cid))
    ordered = sorted(set(findings), key=finding_key)
    severities = set(SEVERITY[code] for code, _ in ordered)
    if "ESCALATE" in severities:
        verdict = "ESCALATE"
    elif "HOLD" in severities:
        verdict = "HOLD"
    else:
        verdict = "HEALTHY"
    return {"verdict": verdict, "rows": rows, "findings": ordered}


def render(doc, result):
    lines = ['%s scope="%s" checks=declared-consistency-not-truth' % (result["verdict"], esc(doc["scope"]))]
    for cid, label, declared, links in result["rows"]:
        parts = ["%s@%s=%s" % (item, eid if eid is not None else "-", RENDER[status])
                 for item, eid, status in links]
        lines.append("%s computed=%s declared=%s links=[%s]" % (esc(cid), label, declared, "; ".join(parts)))
    for code, subject in result["findings"]:
        lines.append("%s %s %s" % (SEVERITY[code], code, esc(subject)))
    return "\n".join(lines) + "\n"


def deny_record(code, detail):
    return 2, "", "DENY %s: %s\n" % (code, esc(detail))


def check_bytes(raw):
    """Return (exit_code, stdout_text, stderr_text) for one statement given as raw bytes."""
    try:
        doc = validate(parse(raw))
    except Deny as d:
        return deny_record(d.code, d.detail)
    result = evaluate(doc)
    return (0 if result["verdict"] == "HEALTHY" else 1), render(doc, result), ""


def run(argv):
    if len(argv) != 1:
        return deny_record("missing_file", "expected exactly one statement path, got %d arguments" % len(argv))
    path = argv[0]
    try:
        with open(path, "rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
    except (OSError, ValueError):
        return deny_record("missing_file", 'cannot read "%s"' % path)
    return check_bytes(raw)


def main(argv=None):
    code, out, err = run(sys.argv[1:] if argv is None else argv)
    sys.stdout.buffer.write(out.encode("ascii"))
    sys.stdout.flush()
    sys.stderr.buffer.write(err.encode("ascii"))
    sys.stderr.flush()
    return code


if __name__ == "__main__":
    sys.exit(main())
