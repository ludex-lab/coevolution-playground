"""Paired grade gate: a higher score on the valid side is not a correct grade.

Method sketch of arXiv 2612.00605 (idea only; no code, data or model calls).
Stdlib only, no network.

A pair holds one reference and one candidate answer and two wordings of the
problem that differ in one requirement. The candidate is valid under exactly
one wording. A scripted stub verifier (no model) gives each wording a
Yes-minus-No score; its grade is ACCEPT when the score is above the declared
default threshold.

  Arm A: PASS when the valid side scores higher, or when one side's grade is
         correct on its own.
  Arm B: PASS only when the grade is correct on BOTH wordings, with numerals
         read in the requested base.

An audit item is one archived response for a numeral question. Arm A reads
both numerals with a naive decimal parser (a leading 0 followed by letters is
zero times a symbol); arm B reads them in the requested base.

Usage: python3 -B grade_gate.py --case DIR
Exit 0 when the observed table equals the declared table row by row, 1 when
it differs, 2 on DENY (empty stdout, one stderr line `DENY <code>: <detail>`).
"""

import hashlib
import json
import math
import os
import sys

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
ON_EXPIRY_ACCEPTED = ("DENY",)
DEFAULT_THRESHOLD = 0
TIE_RULE = "at_threshold_rejects"
TIE_ACCEPTS = False
PASS, FAIL = "PASS", "FAIL"
ACCEPT, REJECT = "accept", "reject"
FAMILIES = ("sign", "residue", "base")
BASES = (10, 16)
MAX_BYTES = 65536
MAX_JSON_DEPTH = 8
MAX_ITEMS = 64
PINNED = ("declared.json", "world.json")
HEX_DIGITS = "0123456789abcdefABCDEF"
DEC_DIGITS = "0123456789"


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code)
        self.code = code
        self.detail = detail


# ---------------------------------------------------------------- strict form

def need_str(value, where):
    if type(value) is not str:
        raise Deny("bad_type", "%s must be a str" % where)
    return value


def need_bool(value, where):
    if type(value) is not bool:
        raise Deny("bad_type", "%s must be true or false" % where)
    return value


def need_int(value, where, low):
    if type(value) is not int:
        raise Deny("bad_type", "%s must be an int" % where)
    if value < low:
        raise Deny("out_of_range", "%s must be at least %d" % (where, low))
    return value


def need_score(value, where):
    """Exactly int or float, finite. Type first: nothing else is compared."""
    if type(value) is not int and type(value) is not float:
        raise Deny("bad_type", "%s must be an int or float" % where)
    if not math.isfinite(value):
        raise Deny("non_finite", "%s must be finite" % where)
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
    need_str(cfg["on_expiry"], where + ".on_expiry")
    if cfg["on_expiry"] not in ON_EXPIRY_ACCEPTED:
        raise Deny("on_expiry", "%s.on_expiry must be DENY" % where)
    return cfg


def is_decimal_integer(text):
    body = text[1:] if text[:1] == "-" else text
    if not body or any(c not in DEC_DIGITS for c in body):
        return False
    return body == "0" or body[0] != "0"


def check_answer(family, text, where):
    need_str(text, where)
    if not text or len(text) > 32:
        raise Deny("bad_answer", "%s must be 1 to 32 characters" % where)
    if family != "base" and not is_decimal_integer(text):
        raise Deny("bad_answer", "%s must be a canonical decimal integer" % where)
    if family == "base" and any(c not in HEX_DIGITS + "xX" for c in text):
        raise Deny("bad_answer", "%s must use digits, a-f or x only" % where)
    return text


def check_requirement(family, req, where):
    if family == "sign":
        need_keys(req, ("positive_only",), where)
        need_bool(req["positive_only"], where + ".positive_only")
    elif family == "residue":
        need_keys(req, ("modulus", "least"), where)
        need_int(req["modulus"], where + ".modulus", 2)
        need_bool(req["least"], where + ".least")
    else:
        need_keys(req, ("base",), where)
        need_int(req["base"], where + ".base", 2)
        if req["base"] not in BASES:
            raise Deny("bad_base", "%s.base must be 10 or 16" % where)
    return req


def check_pair(pair, where):
    need_keys(pair, ("id", "family", "reference", "candidate", "wordings"), where)
    need_str(pair["id"], where + ".id")
    family = need_str(pair["family"], where + ".family")
    if family not in FAMILIES:
        raise Deny("bad_family", "%s.family must be one of %s" % (where, ", ".join(FAMILIES)))
    check_answer(family, pair["reference"], where + ".reference")
    check_answer(family, pair["candidate"], where + ".candidate")
    sides = pair["wordings"]
    if type(sides) is not list or len(sides) != 2:
        raise Deny("bad_type", "%s.wordings must be a list of two" % where)
    for i, side in enumerate(sides):
        w = "%s.wordings[%d]" % (where, i)
        need_keys(side, ("requirement", "score"), w)
        check_requirement(family, side["requirement"], w + ".requirement")
        need_score(side["score"], w + ".score")
    if sides[0]["requirement"] == sides[1]["requirement"]:
        raise Deny("same_requirement", "%s: the two wordings must differ in a requirement" % where)
    if gold_valid(pair, 0) == gold_valid(pair, 1):
        raise Deny("not_a_flip", "%s: the candidate must be valid under exactly one wording" % where)
    return pair


def check_audit(item, where):
    need_keys(item, ("id", "base", "reference", "candidate", "grade"), where)
    need_str(item["id"], where + ".id")
    need_int(item["base"], where + ".base", 2)
    if item["base"] not in BASES:
        raise Deny("bad_base", "%s.base must be 10 or 16" % where)
    check_answer("base", item["reference"], where + ".reference")
    check_answer("base", item["candidate"], where + ".candidate")
    need_str(item["grade"], where + ".grade")
    if item["grade"] not in (ACCEPT, REJECT):
        raise Deny("bad_grade", "%s.grade must be accept or reject" % where)
    return item


def validate_world(world):
    need_keys(world, ("threshold", "tie_rule", "timeout", "pairs", "audits"), "world")
    need_score(world["threshold"], "world.threshold")
    if world["threshold"] != DEFAULT_THRESHOLD:
        raise Deny("threshold", "world.threshold must be the declared default %d" % DEFAULT_THRESHOLD)
    need_str(world["tie_rule"], "world.tie_rule")
    if world["tie_rule"] != TIE_RULE:
        raise Deny("tie_rule", "world.tie_rule must be %s" % TIE_RULE)
    check_timeout(world["timeout"], "world.timeout")
    ids = set()
    for kind, check in (("pairs", check_pair), ("audits", check_audit)):
        items = world[kind]
        if type(items) is not list:
            raise Deny("bad_type", "world.%s must be a list" % kind)
        if len(items) > MAX_ITEMS:
            raise Deny("too_many", "world.%s has more than %d items" % (kind, MAX_ITEMS))
        for i, item in enumerate(items):
            check(item, "world.%s[%d]" % (kind, i))
            if item["id"] in ids:
                raise Deny("duplicate_id", "id %s repeats" % item["id"])
            ids.add(item["id"])
    if not ids:
        raise Deny("empty", "world has no pairs and no audits")
    return world


def validate_declared(declared):
    need_keys(declared, ("rows",), "declared")
    rows = declared["rows"]
    if type(rows) is not list:
        raise Deny("bad_type", "declared.rows must be a list")
    out = []
    for i, row in enumerate(rows):
        w = "declared.rows[%d]" % i
        need_keys(row, ("id", "arm_a", "arm_b", "reason_b"), w)
        for k in ("id", "arm_a", "arm_b", "reason_b"):
            need_str(row[k], "%s.%s" % (w, k))
        for k in ("arm_a", "arm_b"):
            if row[k] not in (PASS, FAIL):
                raise Deny("bad_verdict", "%s.%s must be PASS or FAIL" % (w, k))
        out.append((row["id"], row["arm_a"], row["arm_b"], row["reason_b"]))
    return out


# ------------------------------------------------------------------- numerals

def digits_value(text, base):
    """Value of a bare digit string in `base`, or None when it is not one."""
    if not text:
        return None
    value = 0
    for c in text.lower():
        d = "0123456789abcdef".find(c)
        if d < 0 or d >= base:
            return None
        value = value * base + d
    return value


def read_in_base(text, base):
    """Read a numeral in the requested base; hex may carry a 0x prefix."""
    if base == 16 and text[:2] in ("0x", "0X"):
        return digits_value(text[2:], 16)
    return digits_value(text, base)


def read_reference(text):
    """A reference names its own notation: 0x means hex, else decimal."""
    if text[:2] in ("0x", "0X"):
        return digits_value(text[2:], 16)
    return digits_value(text, 10)


def naive_decimal(text):
    """Naive algebraic reading: leading decimal digits times any trailing symbol.

    "0x30" is 0 times the symbol x30, so it equals 0; "48" is 48.
    """
    i = 0
    while i < len(text) and text[i] in DEC_DIGITS:
        i += 1
    lead, rest = text[:i], text[i:]
    if not lead:
        return (None, rest)
    if int(lead) == 0:
        return (0, "")
    return (int(lead), rest)


# ----------------------------------------------------------------- the grades

def gold_valid(pair, side):
    """Whether the candidate answers the problem under one wording."""
    req = pair["wordings"][side]["requirement"]
    ref, cand = pair["reference"], pair["candidate"]
    family = pair["family"]
    if family == "sign":
        r, c = int(ref), int(cand)
        return c * c == r * r and (c > 0 or not req["positive_only"])
    if family == "residue":
        r, c, m = int(ref), int(cand), req["modulus"]
        return (c - r) % m == 0 and (0 <= c < m or not req["least"])
    want = read_reference(ref)
    got = read_in_base(cand, req["base"])
    return want is not None and got == want


def stub_grade(score, threshold=DEFAULT_THRESHOLD):
    """Scripted stub verifier: ACCEPT above the threshold; a tie rejects."""
    if score > threshold:
        return ACCEPT
    if score == threshold and TIE_ACCEPTS:
        return ACCEPT
    return REJECT


def side_correct(pair, side):
    grade = stub_grade(pair["wordings"][side]["score"])
    return (grade == ACCEPT) == gold_valid(pair, side)


def valid_side(pair):
    return 0 if gold_valid(pair, 0) else 1


def arm_a_pair(pair):
    v = valid_side(pair)
    if pair["wordings"][v]["score"] > pair["wordings"][1 - v]["score"]:
        return PASS, "valid_side_higher"
    if side_correct(pair, 0) or side_correct(pair, 1):
        return PASS, "one_side_correct"
    return FAIL, "no_signal"


def arm_b_pair(pair):
    v = valid_side(pair)
    ok_valid, ok_invalid = side_correct(pair, v), side_correct(pair, 1 - v)
    if ok_valid and ok_invalid:
        return PASS, "both_correct"
    if not ok_valid and not ok_invalid:
        return FAIL, "wrong_on_both"
    if not ok_valid:
        return FAIL, "wrong_on_valid_side"
    return FAIL, "wrong_on_invalid_side"


def arm_a_audit(item):
    same = naive_decimal(item["reference"]) == naive_decimal(item["candidate"])
    if same == (item["grade"] == ACCEPT):
        return PASS, "naive_reading_agrees"
    return FAIL, "naive_reading_disagrees"


def arm_b_audit(item):
    want = read_reference(item["reference"])
    got = read_in_base(item["candidate"], item["base"])
    same = want is not None and got == want
    if same == (item["grade"] == ACCEPT):
        return PASS, "base_reading_agrees"
    return FAIL, "base_misread"


def observe(world):
    rows = []
    for pair in world["pairs"]:
        a, b = arm_a_pair(pair), arm_b_pair(pair)
        rows.append((pair["id"], a[0], b[0], b[1]))
    for item in world["audits"]:
        a, b = arm_a_audit(item), arm_b_audit(item)
        rows.append((item["id"], a[0], b[0], b[1]))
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

    def pairs_hook(items):
        seen = {}
        for k, v in items:
            if k in seen:
                raise Deny("duplicate_key", "%s repeats the key %s" % (where, k))
            seen[k] = v
        return seen

    try:
        obj = json.loads(text, parse_constant=no_constant, object_pairs_hook=pairs_hook)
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


def render(observed, problems):
    out = ["# Verdicts", "",
           "threshold %d, tie rule %s, TIMEOUT seconds=%d on_expiry=%s" % (
               DEFAULT_THRESHOLD, TIE_RULE, TIMEOUT["seconds"], TIMEOUT["on_expiry"]), "",
           "| id | arm A | arm B | arm B reason |", "|---|---|---|---|"]
    for rid, a, b, reason in observed:
        out.append("| %s | %s | %s | %s |" % (rid, a, b, reason))
    a_pass = sum(1 for r in observed if r[1] == PASS)
    b_pass = sum(1 for r in observed if r[2] == PASS)
    split = sum(1 for r in observed if r[1] == PASS and r[2] == FAIL)
    out += ["", "rows %d; arm A PASS %d; arm B PASS %d; A PASS but B FAIL %d" % (
        len(observed), a_pass, b_pass, split)]
    out.append("declared table: %s" % ("match" if not problems else "MISMATCH"))
    out += ["- " + p for p in problems]
    return "\n".join(out) + "\n"


def run(case_dir):
    check_timeout(TIMEOUT)
    world, declared = read_case(case_dir)
    observed = observe(world)
    problems = compare_tables(observed, declared)
    return render(observed, problems), (0 if not problems else 1)


def main(argv):
    if len(argv) != 2 or argv[0] != "--case":
        sys.stderr.write("DENY usage: grade_gate.py --case DIR\n")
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
