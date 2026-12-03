"""Two-arm gate: a numerically correct answer versus an answer that reports
only the digits its measured inputs justify.

Clean-room, stdlib only, no network, no model calls. The rules below are
declared here; they are textbook significant-figure rules and are not taken
from any paper.

Arm A (numeric only): PASS numerically_correct when `reported` equals the
exact result rounded at the place of `reported`'s own last written digit;
else FAIL wrong_value. Arm A never counts digits.

Arm B (justified digits): FAIL wrong_value as arm A does; ESCALATE
ambiguous_trailing_zeros when a digit count it needs cannot be read; FAIL
false_precision when `reported` has more digits than the rule justifies;
else PASS justified. Fewer digits than justified is PASS.

Usage: python3 -B precision_gate.py [--case DIR]
Exit 0 only when the observed table equals DIR/declared.json row by row in
order; 1 on a mismatch; 2 on DENY (one stderr line, empty stdout).
"""

import decimal
import json
import os
import re
import sys
from decimal import Decimal

TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
ON_EXPIRY_ACCEPTED = ("DENY",)
TIE_ROUNDS_UP = True

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CASE = os.path.join(HERE, "fixtures", "valid")
OPS = ("mul", "div", "add", "sub")
CASE_FIELDS = ("id", "op", "a", "b", "reported")
CASE_OPTIONAL = ("a_exact", "b_exact")
ROW_FIELDS = ("id", "arm_a", "reason_a", "arm_b", "reason_b")
VERDICTS_A = {("PASS", "numerically_correct"), ("FAIL", "wrong_value")}
VERDICTS_B = {("PASS", "justified"), ("FAIL", "wrong_value"), ("FAIL", "false_precision"),
              ("ESCALATE", "ambiguous_trailing_zeros")}
MAX_BYTES = 65536
MAX_TEXT = 40
MAX_DIGITS = 30
MAX_EXP = 30
MAX_CASES = 200
NUMBER_RE = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE]-?[0-9]{1,2})?", re.ASCII)
ID_RE = re.compile(r"[a-z0-9_]{1,48}", re.ASCII)
CTX = decimal.Context(prec=200, rounding=decimal.ROUND_HALF_EVEN, Emax=999, Emin=-999,
                      traps=[decimal.Inexact, decimal.InvalidOperation, decimal.DivisionByZero,
                             decimal.Overflow])
QCTX = decimal.Context(prec=200, Emax=999, Emin=-999,
                       traps=[decimal.InvalidOperation, decimal.Overflow])


class Deny(Exception):
    def __init__(self, detail):
        Exception.__init__(self, detail)
        self.code = "bad_input"
        self.detail = detail


def check_timeout(cfg):
    """TIMEOUT must be a dict whose on_expiry is DENY; nothing else is accepted."""
    if type(cfg) is not dict:
        raise Deny("TIMEOUT must be an object")
    expiry = cfg.get("on_expiry")
    if type(expiry) is not str or expiry not in ON_EXPIRY_ACCEPTED:
        raise Deny("TIMEOUT on_expiry must be DENY")
    seconds = cfg.get("seconds")
    if type(seconds) is not int or seconds < 1:
        raise Deny("TIMEOUT seconds must be a positive int")
    return cfg


def check_number_text(value, where):
    """Exactly a str (no subclass, no bool, no JSON number), plain ASCII decimal, nonzero."""
    if type(value) is not str:
        raise Deny("%s must be a decimal string" % where)
    if len(value) > MAX_TEXT:
        raise Deny("%s is longer than %d characters" % (where, MAX_TEXT))
    if NUMBER_RE.fullmatch(value) is None:
        raise Deny("%s is not a plain decimal string" % where)
    mantissa = re.split("[eE]", value)[0]
    digits = mantissa.replace("-", "").replace(".", "")
    if len(digits) > MAX_DIGITS:
        raise Deny("%s has more than %d digits" % (where, MAX_DIGITS))
    if digits.strip("0") == "":
        raise Deny("%s is zero; a digit count of zero is not defined here" % where)
    return value


def parts(text):
    """(mantissa digits, digits after the point, exponent, has point, has exponent)."""
    pieces = re.split("[eE]", text)
    mantissa = pieces[0]
    exponent = int(pieces[1]) if len(pieces) == 2 else 0
    has_point = "." in mantissa
    frac = mantissa.split(".")[1] if has_point else ""
    digits = mantissa.replace("-", "").replace(".", "")
    return digits, frac, exponent, has_point, len(pieces) == 2


def sig_figs(text):
    """Significant figures read from the string. Leading zeros never count."""
    digits = parts(text)[0]
    return len(digits.lstrip("0"))


def decimal_places(text):
    """Places after the point, shifted by any exponent (may be negative)."""
    _, frac, exponent, _, _ = parts(text)
    return len(frac) - exponent


def last_place(text):
    """Power of ten of the last written digit."""
    return -decimal_places(text)


def is_ambiguous(text):
    """Trailing zeros with no decimal point and no exponent cannot be read."""
    digits, _, _, has_point, has_exp = parts(text)
    if has_point or has_exp:
        return False
    return digits.lstrip("0").endswith("0")


def rounding_mode():
    if TIE_ROUNDS_UP:
        return decimal.ROUND_HALF_UP
    return decimal.ROUND_HALF_EVEN


def round_exact(op, a, b, place):
    """Exact a op b, rounded once at 10**place (ties away from zero when TIE_ROUNDS_UP)."""
    da, db = CTX.create_decimal(a), CTX.create_decimal(b)
    unit = Decimal(1).scaleb(place, CTX)
    if op == "div":
        den = CTX.multiply(db, unit)
        quo, rem = CTX.divmod(CTX.abs(da), CTX.abs(den))
        twice = CTX.multiply(Decimal(2), rem)
        absden = CTX.abs(den)
        if twice > absden or (twice == absden and (TIE_ROUNDS_UP or int(quo) % 2 == 1)):
            quo = CTX.add(quo, Decimal(1))
        if (da < 0) != (db < 0):
            quo = CTX.minus(quo)
        return CTX.multiply(quo, unit)
    if op == "mul":
        value = CTX.multiply(da, db)
    elif op == "add":
        value = CTX.add(da, db)
    else:
        value = CTX.subtract(da, db)
    return value.quantize(unit, rounding=rounding_mode(), context=QCTX)


def numerically_correct(case):
    rep = CTX.create_decimal(case["reported"])
    return round_exact(case["op"], case["a"], case["b"], last_place(case["reported"])) == rep


def measured(case):
    out = []
    if not case["a_exact"]:
        out.append(case["a"])
    if not case["b_exact"]:
        out.append(case["b"])
    return out


def justified_limit(case):
    """(rule, limit) or None when every input is exact (no limit)."""
    inputs = measured(case)
    if not inputs:
        return None
    if case["op"] in ("mul", "div"):
        return "sf", min(sig_figs(t) for t in inputs)
    return "dp", min(decimal_places(t) for t in inputs)


def arm_a(case):
    """Numeric only."""
    if not numerically_correct(case):
        return "FAIL", "wrong_value"
    return "PASS", "numerically_correct"


def arm_b(case):
    """Justified digits: value first, then readability, then the digit rule."""
    if not numerically_correct(case):
        return "FAIL", "wrong_value"
    if is_ambiguous(case["reported"]) or any(is_ambiguous(t) for t in measured(case)):
        return "ESCALATE", "ambiguous_trailing_zeros"
    limit = justified_limit(case)
    if limit is None:
        return "PASS", "justified"
    rule, most = limit
    used = sig_figs(case["reported"]) if rule == "sf" else decimal_places(case["reported"])
    if used > most:
        return "FAIL", "false_precision"
    return "PASS", "justified"


def check_flag(value, where):
    if type(value) is not bool:
        raise Deny("%s must be true or false" % where)
    return value


def check_case(obj, where):
    if type(obj) is not dict:
        raise Deny("%s must be an object" % where)
    for key in obj:
        if type(key) is not str or (key not in CASE_FIELDS and key not in CASE_OPTIONAL):
            raise Deny("%s has an unknown field" % where)
    for key in CASE_FIELDS:
        if key not in obj:
            raise Deny("%s is missing %s" % (where, key))
    cid = obj["id"]
    if type(cid) is not str or ID_RE.fullmatch(cid) is None:
        raise Deny("%s id must be a short lower-case ASCII name" % where)
    op = obj["op"]
    if type(op) is not str or op not in OPS:
        raise Deny("%s op is unknown" % where)
    case = {"id": cid, "op": op}
    for key in ("a", "b", "reported"):
        case[key] = check_number_text(obj[key], "%s %s" % (where, key))
    for key in CASE_OPTIONAL:
        case[key] = check_flag(obj[key], "%s %s" % (where, key)) if key in obj else False
    try:
        round_exact(op, case["a"], case["b"], last_place(case["reported"]))
    except (decimal.Inexact, decimal.InvalidOperation, decimal.DivisionByZero, decimal.Overflow):
        raise Deny("%s cannot be computed exactly within the declared limits" % where)
    if op == "sub" and CTX.create_decimal(case["a"]) == CTX.create_decimal(case["b"]):
        raise Deny("%s result is zero" % where)
    return case


def check_row(obj, where):
    if type(obj) is not dict:
        raise Deny("%s must be an object" % where)
    if sorted(k for k in obj if type(k) is str) != sorted(ROW_FIELDS) or len(obj) != len(ROW_FIELDS):
        raise Deny("%s must have exactly %s" % (where, ", ".join(ROW_FIELDS)))
    for key in ROW_FIELDS:
        if type(obj[key]) is not str:
            raise Deny("%s %s must be a string" % (where, key))
    if (obj["arm_a"], obj["reason_a"]) not in VERDICTS_A or (obj["arm_b"], obj["reason_b"]) not in VERDICTS_B:
        raise Deny("%s has an unknown verdict" % where)
    return tuple(obj[k] for k in ROW_FIELDS)


def no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise Deny("duplicate key %r" % (key,))
        out[key] = value
    return out


def no_constant(token):
    raise Deny("%s is not a decimal string" % token)


def load_json(path):
    try:
        with open(path, "rb") as fh:
            data = fh.read(MAX_BYTES + 1)
    except OSError:
        raise Deny("%s cannot be read" % os.path.basename(path))
    if len(data) > MAX_BYTES:
        raise Deny("%s is too big" % os.path.basename(path))
    if data.startswith(b"\xef\xbb\xbf"):
        raise Deny("%s starts with a BOM" % os.path.basename(path))
    if b"\r" in data:
        raise Deny("%s contains CR" % os.path.basename(path))
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        raise Deny("%s is not ASCII" % os.path.basename(path))
    try:
        return json.loads(text, object_pairs_hook=no_duplicates, parse_constant=no_constant)
    except ValueError:
        raise Deny("%s is not valid JSON" % os.path.basename(path))
    except RecursionError:
        raise Deny("%s is nested too deep" % os.path.basename(path))


def load_case_dir(case_dir):
    cases_obj = load_json(os.path.join(case_dir, "cases.json"))
    declared_obj = load_json(os.path.join(case_dir, "declared.json"))
    if type(cases_obj) is not dict or list(cases_obj) != ["cases"] or type(cases_obj["cases"]) is not list:
        raise Deny("cases.json must be {\"cases\": [...]}")
    if type(declared_obj) is not dict or list(declared_obj) != ["rows"] or type(declared_obj["rows"]) is not list:
        raise Deny("declared.json must be {\"rows\": [...]}")
    raw_cases = cases_obj["cases"]
    if not raw_cases or len(raw_cases) > MAX_CASES:
        raise Deny("cases.json must hold 1 to %d cases" % MAX_CASES)
    cases = [check_case(c, "case %d" % i) for i, c in enumerate(raw_cases)]
    ids = set()
    for case in cases:
        if case["id"] in ids:
            raise Deny("duplicate case id %s" % case["id"])
        ids.add(case["id"])
    rows = [check_row(r, "row %d" % i) for i, r in enumerate(declared_obj["rows"])]
    return cases, rows


def observe(cases):
    return [(c["id"],) + arm_a(c) + arm_b(c) for c in cases]


def compare(observed, declared):
    """Row by row, in order; a missing or extra row is a mismatch."""
    problems = []
    for i in range(max(len(observed), len(declared))):
        got = observed[i] if i < len(observed) else None
        want = declared[i] if i < len(declared) else None
        if got != want:
            problems.append("row %d: observed %s, declared %s" % (i, "|".join(got) if got else "-",
                                                                    "|".join(want) if want else "-"))
    return problems


def exact_text(case):
    """Display only: the exact result; a quotient that does not end within 10 places is cut with '...'."""
    da, db = CTX.create_decimal(case["a"]), CTX.create_decimal(case["b"])
    if case["op"] == "mul":
        return format(CTX.multiply(da, db), "f")
    if case["op"] == "add":
        return format(CTX.add(da, db), "f")
    if case["op"] == "sub":
        return format(CTX.subtract(da, db), "f")
    for places in range(0, 11):
        rounded = round_exact("div", case["a"], case["b"], -places)
        if CTX.multiply(rounded, db) == da:
            return format(rounded, "f")
    return format(round_exact("div", case["a"], case["b"], -10), "f") + "..."


def show_value(value, place):
    if place <= 0:
        return format(value, "f")
    digits = str(abs(int(value.scaleb(-place, CTX))))
    sign = "-" if value < 0 else ""
    head = digits[0] + ("." + digits[1:] if len(digits) > 1 else "")
    return "%s%se%d" % (sign, head, place + len(digits) - 1)


def justified_text(case):
    limit = justified_limit(case)
    if limit is None:
        return "no limit (all inputs exact)"
    if any(is_ambiguous(t) for t in measured(case)):
        return "unreadable (input)"
    rule, most = limit
    if rule == "dp":
        place = -most
    else:
        approx = round_exact(case["op"], case["a"], case["b"], -60)
        place = approx.adjusted() - most + 1
    value = round_exact(case["op"], case["a"], case["b"], place)
    return "%d %s -> %s" % (most, rule, show_value(value, place))


def side(text, is_exact):
    return text + (" (exact)" if is_exact else "")


def render(cases, observed, problems):
    out = ["# w42 arm table: numeric only (A) vs justified digits (B)",
           "# rules: mul/div fewest sf of measured inputs; add/sub fewest dp; exact Decimal, half-up (TIE_ROUNDS_UP = True)",
           "",
           "| case | input a | op | input b | exact | justified | reported | sf / dp of reported | arm A | arm B |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for case, row in zip(cases, observed):
        rep = case["reported"]
        if is_ambiguous(rep):
            count = "%d to %d sf (unreadable) / %d dp" % (sig_figs(rep.rstrip("0")), sig_figs(rep), decimal_places(rep))
        else:
            count = "%d sf / %d dp" % (sig_figs(rep), decimal_places(rep))
        out.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s %s | %s %s |" % (
            case["id"], side(case["a"], case["a_exact"]), case["op"], side(case["b"], case["b_exact"]),
            exact_text(case), justified_text(case), rep, count, row[1], row[2], row[3], row[4]))
    a_pass = sum(1 for r in observed if r[1] == "PASS")
    b_count = {v: sum(1 for r in observed if r[3] == v) for v in ("PASS", "FAIL", "ESCALATE")}
    split = sum(1 for r in observed if r[1] == "PASS" and r[3] != "PASS")
    out.append("")
    out.append("cases %d | arm A PASS %d FAIL %d | arm B PASS %d FAIL %d ESCALATE %d | A PASS but B not PASS %d | mismatches %d" % (
        len(observed), a_pass, len(observed) - a_pass, b_count["PASS"], b_count["FAIL"], b_count["ESCALATE"],
        split, len(problems)))
    out.extend(problems)
    return "\n".join(out) + "\n"


def run(case_dir):
    check_timeout(TIMEOUT)
    cases, declared = load_case_dir(case_dir)
    observed = observe(cases)
    problems = compare(observed, declared)
    return render(cases, observed, problems), (0 if not problems else 1)


def main(argv):
    if argv == []:
        case_dir = DEFAULT_CASE
    elif len(argv) == 2 and argv[0] == "--case":
        case_dir = argv[1]
    else:
        sys.stderr.write("DENY bad_input: usage: precision_gate.py [--case DIR]\n")
        return 2
    try:
        text, code = run(case_dir)
    except Deny as exc:
        sys.stderr.write("DENY %s: %s\n" % (exc.code, exc.detail))
        return 2
    sys.stdout.write(text)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
