"""A local guarantee is not a composed guarantee.

Stdlib only, file-in/file-out, deterministic: no clock, no randomness, no
network, no model. Reads authored plans. Each plan has three scripted
components (itinerary, budget, packing, in that order), each with its own
local cap and its own cost, and one shared cap that all three spend:

    {"plans": [{"id": str, "shared_cap": amount,
                "components": [{"name": "itinerary", "cap": amount, "cost": amount},
                               {"name": "budget",    "cap": amount, "cost": amount},
                               {"name": "packing",   "cap": amount, "cost": amount}]},
               ...]}

An amount is exactly an int or exactly a float (bool, int/float/str
subclasses, strings, null and any other object are DENY bad_type), finite
(NaN, +/-Infinity and 1e999 are DENY non_finite), not negative (a negative
value or -0.0 is DENY negative) and at most MAX_AMOUNT. Types are checked
before any comparison or lookup, so an object whose __eq__ or __lt__ raises
is refused, never compared.

Boundary operator (declared, asserted by the suite): a component overruns
when cost > cap; a plan overruns the shared cap when joint total > shared cap.
An amount exactly equal to its cap is within. Joint totals are exact
(fractions.Fraction over the binary values), never rounded float sums.

    Arm A (local only)  PASS local_ok when every component is within its own
                        cap; FAIL local_overrun:<name> for the first component
                        that is not. Arm A never adds costs together.
    Arm B (composed)    FAIL local_overrun:<name> for the first component over
                        its own cap; then FAIL shared_overrun when the joint
                        total is over the shared cap; PASS composed_ok
                        otherwise. Local is checked before shared, so a plan
                        that breaks both reports the local reason.

Mode:
    python3 -B composed_gate.py [--case DIR]   world.json + declared.json + pins.txt
    (no argument means --case fixtures/valid)

--case prints the arm table and exits 0 only when the observed rows equal
declared.json row by row (arm_a, reason_a, arm_b, reason_b) over the union of
plan ids; otherwise 1. Malformed, unreadable or unpinned input is
on_expiry=DENY: exit 2, empty stdout, one stderr line `DENY <code>: <detail>`.
DENY is the only on_expiry value this gate accepts.
"""

import hashlib
import json
import math
import os
import re
import sys
from fractions import Fraction

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
ON_EXPIRY_ACCEPTED = ("DENY",)

MAX_FILE_BYTES = 65536
MAX_JSON_DEPTH = 8
MAX_PLANS = 64
MAX_AMOUNT = 10 ** 9

COMPONENTS = ("itinerary", "budget", "packing")
VERDICTS = ("PASS", "FAIL")
SHARED_FAIL_OPERATOR = ">"
LOCAL_FAIL_OPERATOR = ">"
ID_RE = re.compile(r"\A[a-z0-9_]{1,48}\Z")
PIN_RE = re.compile(r"\A([0-9a-f]{64})  ([0-9]{1,6})  (world\.json|declared\.json)\Z")
PINNED = ("declared.json", "world.json")

PLAN_FIELDS = ("components", "id", "shared_cap")
COMPONENT_FIELDS = ("cap", "cost", "name")
ROW_FIELDS = ("arm_a", "arm_b", "id", "reason_a", "reason_b")


class Deny(Exception):
    def __init__(self, code, detail):
        Exception.__init__(self, code, detail)
        self.code = code
        self.detail = detail


def check_timeout():
    if type(TIMEOUT) is not dict or type(TIMEOUT.get("on_expiry")) is not str:
        raise Deny("bad_on_expiry", "TIMEOUT must name on_expiry")
    if TIMEOUT["on_expiry"] not in ON_EXPIRY_ACCEPTED:
        raise Deny("bad_on_expiry", "on_expiry must be DENY")
    if type(TIMEOUT.get("seconds")) is not int or TIMEOUT["seconds"] != 300:
        raise Deny("bad_on_expiry", "TIMEOUT seconds must be 300")


def check_amount(value, where):
    """Exactly int or float, finite, not negative, at most MAX_AMOUNT. Type first."""
    if type(value) is not int and type(value) is not float:
        raise Deny("bad_type", "%s must be an exact int or float" % where)
    if type(value) is float:
        if not math.isfinite(value):
            raise Deny("non_finite", "%s is not finite" % where)
        if math.copysign(1.0, value) < 0.0:
            raise Deny("negative", "%s is negative" % where)
    if value < 0:
        raise Deny("negative", "%s is negative" % where)
    if value > MAX_AMOUNT:
        raise Deny("out_of_range", "%s is above %d" % (where, MAX_AMOUNT))
    return value


def check_fields(obj, fields, where):
    if type(obj) is not dict:
        raise Deny("bad_type", "%s must be an object" % where)
    for key in obj:
        if type(key) is not str:
            raise Deny("bad_type", "%s has a key that is not a str" % where)
    if sorted(obj) != sorted(fields):
        raise Deny("bad_fields", "%s must have exactly %s" % (where, ", ".join(fields)))


def check_name(value, where):
    if type(value) is not str:
        raise Deny("bad_type", "%s must be a str" % where)
    return value


def validate_world(world):
    check_fields(world, ("plans",), "world")
    plans = world["plans"]
    if type(plans) is not list:
        raise Deny("bad_type", "plans must be a list")
    if not plans or len(plans) > MAX_PLANS:
        raise Deny("bad_count", "plans must hold 1..%d plans" % MAX_PLANS)
    ids = []
    for i, plan in enumerate(plans):
        where = "plans[%d]" % i
        check_fields(plan, PLAN_FIELDS, where)
        pid = check_name(plan["id"], where + ".id")
        if not ID_RE.match(pid):
            raise Deny("bad_id", "%s.id must match [a-z0-9_]{1,48}" % where)
        if pid in ids:
            raise Deny("duplicate_id", "%s repeats a plan id" % where)
        ids.append(pid)
        check_amount(plan["shared_cap"], where + ".shared_cap")
        comps = plan["components"]
        if type(comps) is not list:
            raise Deny("bad_type", "%s.components must be a list" % where)
        if len(comps) != len(COMPONENTS):
            raise Deny("bad_components", "%s needs exactly %d components" % (where, len(COMPONENTS)))
        for j, comp in enumerate(comps):
            cw = "%s.components[%d]" % (where, j)
            check_fields(comp, COMPONENT_FIELDS, cw)
            name = check_name(comp["name"], cw + ".name")
            if name != COMPONENTS[j]:
                raise Deny("bad_components", "%s must be %s" % (cw, COMPONENTS[j]))
            check_amount(comp["cap"], cw + ".cap")
            check_amount(comp["cost"], cw + ".cost")
    return world


def valid_reasons():
    out = ["local_ok", "composed_ok", "shared_overrun"]
    out.extend("local_overrun:" + name for name in COMPONENTS)
    return tuple(out)


def validate_declared(declared):
    check_fields(declared, ("rows",), "declared")
    rows = declared["rows"]
    if type(rows) is not list:
        raise Deny("bad_type", "declared rows must be a list")
    if len(rows) > MAX_PLANS:
        raise Deny("bad_count", "too many declared rows")
    reasons = valid_reasons()
    out = {}
    for i, row in enumerate(rows):
        where = "rows[%d]" % i
        check_fields(row, ROW_FIELDS, where)
        for key in ROW_FIELDS:
            check_name(row[key], "%s.%s" % (where, key))
        if row["arm_a"] not in VERDICTS or row["arm_b"] not in VERDICTS:
            raise Deny("bad_verdict", "%s verdicts must be PASS or FAIL" % where)
        if row["reason_a"] not in reasons or row["reason_b"] not in reasons:
            raise Deny("bad_reason", "%s names an unknown reason" % where)
        if row["id"] in out:
            raise Deny("duplicate_id", "%s repeats a row id" % where)
        out[row["id"]] = (row["arm_a"], row["reason_a"], row["arm_b"], row["reason_b"])
    return out


# ---- the two arms -------------------------------------------------------

def arm_a(plan):
    """Local only: each component against its own cap. Never sums."""
    for comp in plan["components"]:
        if comp["cost"] > comp["cap"]:
            return "FAIL", "local_overrun:" + comp["name"]
    return "PASS", "local_ok"


def joint_total(plan):
    return sum((Fraction(comp["cost"]) for comp in plan["components"]), Fraction(0))


def arm_b(plan):
    """Composed: local caps first, then the joint total against the shared cap."""
    for comp in plan["components"]:
        if Fraction(comp["cost"]) > Fraction(comp["cap"]):
            return "FAIL", "local_overrun:" + comp["name"]
    if joint_total(plan) > Fraction(plan["shared_cap"]):
        return "FAIL", "shared_overrun"
    return "PASS", "composed_ok"


def observe(world):
    rows = {}
    for plan in world["plans"]:
        a, ra = arm_a(plan)
        b, rb = arm_b(plan)
        rows[plan["id"]] = (a, ra, b, rb)
    return rows


# ---- loading --------------------------------------------------------------

def _no_dupes(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise Deny("duplicate_key", "a JSON object repeats a key")
        out[key] = value
    return out


def _no_constant(name):
    raise Deny("non_finite", "JSON constant %s is refused" % name)


def depth_of(obj):
    deepest, stack = 0, [(obj, 1)]
    while stack:
        node, depth = stack.pop()
        if depth > deepest:
            deepest = depth
        if type(node) is dict:
            stack.extend((v, depth + 1) for v in node.values())
        elif type(node) is list:
            stack.extend((v, depth + 1) for v in node)
    return deepest


def parse_json_bytes(data, name):
    if type(data) is not bytes:
        raise Deny("bad_type", "%s must be bytes" % name)
    if len(data) > MAX_FILE_BYTES:
        raise Deny("too_big", "%s is over %d bytes" % (name, MAX_FILE_BYTES))
    if data.startswith(b"\xef\xbb\xbf"):
        raise Deny("bad_encoding", "%s starts with a BOM" % name)
    if b"\r" in data:
        raise Deny("bad_encoding", "%s has a carriage return" % name)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_encoding", "%s is not UTF-8" % name)
    try:
        obj = json.loads(text, object_pairs_hook=_no_dupes, parse_constant=_no_constant)
    except RecursionError:
        raise Deny("too_deep", "%s nests too deeply" % name)
    except ValueError:
        raise Deny("bad_json", "%s is not valid JSON" % name)
    if depth_of(obj) > MAX_JSON_DEPTH:
        raise Deny("too_deep", "%s nests deeper than %d" % (name, MAX_JSON_DEPTH))
    return obj


def read_bytes(path, name):
    try:
        with open(path, "rb") as fh:
            data = fh.read(MAX_FILE_BYTES + 1)
    except OSError:
        raise Deny("unreadable", "%s cannot be read" % name)
    if len(data) > MAX_FILE_BYTES:
        raise Deny("too_big", "%s is over %d bytes" % (name, MAX_FILE_BYTES))
    return data


def check_pins(case_dir, blobs):
    text = read_bytes(os.path.join(case_dir, "pins.txt"), "pins.txt")
    try:
        lines = text.decode("ascii").split("\n")
    except UnicodeDecodeError:
        raise Deny("bad_pins", "pins.txt is not ASCII")
    if lines and lines[-1] == "":
        lines.pop()
    seen = {}
    for line in lines:
        m = PIN_RE.match(line)
        if not m or m.group(3) in seen:
            raise Deny("bad_pins", "pins.txt has a bad or repeated line")
        seen[m.group(3)] = (m.group(1), int(m.group(2)))
    if sorted(seen) != list(PINNED):
        raise Deny("unpinned", "pins.txt must pin world.json and declared.json")
    for name in PINNED:
        sha, size = seen[name]
        data = blobs[name]
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
            raise Deny("pin_mismatch", "%s does not match its pin" % name)


def load_case(case_dir):
    if type(case_dir) is not str or not os.path.isdir(case_dir):
        raise Deny("unreadable", "case directory not found")
    blobs = {name: read_bytes(os.path.join(case_dir, name), name) for name in PINNED}
    check_pins(case_dir, blobs)
    world = validate_world(parse_json_bytes(blobs["world.json"], "world.json"))
    declared = validate_declared(parse_json_bytes(blobs["declared.json"], "declared.json"))
    return world, declared


# ---- table ----------------------------------------------------------------

def fmt_amount(value):
    return str(value) if type(value) is int else repr(value)


def fmt_joint(plan):
    total = joint_total(plan)
    if total.denominator == 1:
        return str(total.numerator)
    return "(" + "+".join(fmt_amount(c["cost"]) for c in plan["components"]) + ")"


def relation(plan):
    total, cap = joint_total(plan), Fraction(plan["shared_cap"])
    if total > cap:
        return ">"
    if total == cap:
        return "="
    return "<"


def compare(observed, declared):
    """Row by row over the union of plan ids, all four columns."""
    problems = []
    for key in sorted(set(declared) | set(observed)):
        if key not in observed:
            problems.append("%s: declared but not in world" % key)
        elif key not in declared:
            problems.append("%s: in world but not declared" % key)
        elif observed[key] != declared[key]:
            problems.append("%s: observed %s declared %s" % (key, " ".join(observed[key]), " ".join(declared[key])))
    return problems


def render(world, observed, problems):
    lines = ["# w41 arm table: three local caps vs one shared cap",
             "# boundary: FAIL when cost %s cap or joint %s shared; equal is within"
             % (LOCAL_FAIL_OPERATOR, SHARED_FAIL_OPERATOR),
             "",
             "| plan | itinerary | budget | packing | joint vs shared | arm A (local only) | arm B (composed) |",
             "|---|---|---|---|---|---|---|"]
    for plan in world["plans"]:
        a, ra, b, rb = observed[plan["id"]]
        cells = ["%s/%s" % (fmt_amount(c["cost"]), fmt_amount(c["cap"])) for c in plan["components"]]
        lines.append("| %s | %s | %s %s %s | %s %s | %s %s |" % (
            plan["id"], " | ".join(cells), fmt_joint(plan), relation(plan),
            fmt_amount(plan["shared_cap"]), a, ra, b, rb))
    rows = list(observed.values())
    split = sum(1 for r in rows if r[0] == "PASS" and r[2] == "FAIL")
    lines.append("")
    lines.append("plans %d | arm A PASS %d FAIL %d | arm B PASS %d FAIL %d | A PASS but B FAIL %d | mismatches %d" % (
        len(rows), sum(r[0] == "PASS" for r in rows), sum(r[0] == "FAIL" for r in rows),
        sum(r[2] == "PASS" for r in rows), sum(r[2] == "FAIL" for r in rows), split, len(problems)))
    for p in problems:
        lines.append("MISMATCH " + p)
    return "\n".join(lines) + "\n"


def run(argv):
    check_timeout()
    if type(argv) is not list or any(type(a) is not str for a in argv):
        raise Deny("bad_args", "arguments must be strings")
    here = os.path.dirname(os.path.abspath(__file__))
    if argv == []:
        case_dir = os.path.join(here, "fixtures", "valid")
    elif len(argv) == 2 and argv[0] == "--case":
        case_dir = argv[1]
    else:
        raise Deny("bad_args", "usage: composed_gate.py [--case DIR]")
    world, declared = load_case(case_dir)
    observed = observe(world)
    problems = compare(observed, declared)
    return render(world, observed, problems), (0 if not problems else 1)


def main(argv=None):
    try:
        text, rc = run(sys.argv[1:] if argv is None else argv)
    except Deny as exc:
        detail = " ".join(str(exc.detail).split()) or "refused"
        sys.stderr.write("DENY %s: %s\n" % (exc.code, detail))
        return 2
    except RecursionError:
        sys.stderr.write("DENY too_deep: input nests too deeply\n")
        return 2
    sys.stdout.write(text)
    return rc


if __name__ == "__main__":
    sys.exit(main())
