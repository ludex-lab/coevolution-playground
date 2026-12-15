"""w54 nopo_gate: rule-card promotion under a one-sided verifier (clean-room stdlib toy).

Usage: python3 -B nopo_gate.py <simulate|gate> <input.json>

Exit codes: 0 HEALTHY, 1 HOLD or ESCALATE, 2 DENY (empty stdout, one stderr line).
Exact Fraction arithmetic; shares live on a 2^-64 grid after every step.
"""
import json
import os
import re
import stat
import sys
from fractions import Fraction
from math import comb

sys.dont_write_bytecode = True

GRID_BITS = 64
ONE = 1 << GRID_BITS
BIT_BUDGET = 8192
MAX_BYTES = 65536
MAX_DEPTH = 6
BOM = b"\xef\xbb\xbf"

SIM_SCHEMA = "w54-simulate/1"
GATE_SCHEMA = "w54-gate/1"
SIM_KEYS = ("schema", "rule", "cards", "steps", "eta", "group", "gamma", "beta",
            "shortcut_budget", "on_unmeasured")
SIM_CARD_KEYS = ("id", "kind", "falsify", "weight")
GATE_KEYS = ("schema", "rule", "verifier_one_sided", "cards", "on_unmeasured")
GATE_CARD_KEYS = ("id", "checks", "refuted", "confirmed")
KINDS = ("genuine", "shortcut", "broken")

ID_RE = re.compile(r"[a-z][a-z0-9_-]{0,31}", re.ASCII)
RAT_RE = re.compile(r"(0|[1-9][0-9]{0,2})(/[1-9][0-9]{0,2})?", re.ASCII)

# Closed DENY set (22 codes) with fixed ASCII detail templates (never input text).
DENY_DETAIL = {
    "bad_argv": "expected <simulate|gate> <input.json>",
    "io_error": "input is missing, unreadable or not a regular file",
    "input_too_large": "input exceeds 65536 bytes",
    "bom_rejected": "input starts with a UTF-8 byte order mark",
    "bad_utf8": "input is not strict UTF-8",
    "too_deep": "JSON nesting exceeds depth 6",
    "non_finite": "NaN or Infinity token",
    "duplicate_key": "duplicate object key",
    "bad_json": "input is not one JSON document",
    "bad_schema": "schema value or document shape is wrong",
    "unknown_key": "key not in schema",
    "missing_field": "required key absent",
    "bad_type": "field has the wrong JSON type",
    "bad_id": "id does not match [a-z][a-z0-9_-]{0,31}",
    "bad_rational": "rational does not match the ASCII grammar",
    "empty_input": "cards list is empty",
    "insufficient_candidates": "at least 2 cards are required",
    "count_cap": "a count is outside its cap",
    "duplicate_id": "card ids repeat",
    "bad_on_unmeasured": "on_unmeasured must be HOLD",
    "domain_error": "a value is outside its domain",
    "bit_budget_exceeded": "arithmetic bit budget exceeded",
}
DENY_CODES = tuple(DENY_DETAIL)

STATS = {"max_bits": 0}


class Deny(Exception):
    def __init__(self, code):
        Exception.__init__(self, code)
        self.code = code


# ---------------------------------------------------------------- input stage
def read_input(path):
    try:
        st = os.stat(path)
    except (OSError, ValueError):
        raise Deny("io_error")
    if not stat.S_ISREG(st.st_mode):
        raise Deny("io_error")
    try:
        with open(path, "rb") as fh:
            return fh.read(MAX_BYTES + 1)
    except OSError:
        raise Deny("io_error")


def depth_scan(text):
    """Single left-to-right sweep; string and escape aware; no regex, no recursion."""
    depth = 0
    deepest = 0
    in_str = False
    esc = False
    for ch in text:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "[" or ch == "{":
            depth += 1
            if depth > deepest:
                deepest = depth
        elif ch == "]" or ch == "}":
            depth -= 1
    return deepest


def _non_finite(token):
    raise Deny("non_finite")


def _pairs(pairs):
    seen = set()
    for k, _ in pairs:
        if k in seen:
            raise Deny("duplicate_key")
        seen.add(k)
    return dict(pairs)


def decode(data):
    if len(data) > MAX_BYTES:
        raise Deny("input_too_large")
    if data[:3] == BOM:
        raise Deny("bom_rejected")
    try:
        text = data.decode("utf-8", "strict")
    except UnicodeDecodeError:
        raise Deny("bad_utf8")
    if depth_scan(text) > MAX_DEPTH:
        raise Deny("too_deep")
    # parse_constant fires at the NaN/Infinity token; object_pairs_hook fires
    # when an object closes.  The first event raised wins.
    try:
        doc = json.loads(text, parse_constant=_non_finite, object_pairs_hook=_pairs)
    except Deny:
        raise
    except ValueError:
        raise Deny("bad_json")
    return doc


# ---------------------------------------------------------------- schema stage
def _is_int(x):
    return type(x) is int


def _is_bool(x):
    return type(x) is bool


def _is_str(x):
    return type(x) is str


SIM_TYPES = {"schema": _is_str, "rule": _is_str, "cards": lambda x: type(x) is list,
             "steps": _is_int, "eta": _is_str, "group": _is_int, "gamma": _is_int,
             "beta": _is_int, "shortcut_budget": _is_str, "on_unmeasured": _is_str}
SIM_CARD_TYPES = {"id": _is_str, "kind": _is_str, "falsify": _is_str, "weight": _is_str}
GATE_TYPES = {"schema": _is_str, "rule": _is_str, "verifier_one_sided": _is_bool,
              "cards": lambda x: type(x) is list, "on_unmeasured": _is_str}
GATE_CARD_TYPES = {"id": _is_str, "checks": _is_int, "refuted": _is_int,
                   "confirmed": _is_bool}


def check_shape(doc, schema, keys, types, card_keys, card_types):
    if type(doc) is not dict:
        raise Deny("bad_schema")
    if "schema" in doc and _is_str(doc["schema"]) and doc["schema"] != schema:
        raise Deny("bad_schema")
    for k in doc:
        if k not in keys:
            raise Deny("unknown_key")
    for k in keys:
        if k not in doc:
            raise Deny("missing_field")
    for k in keys:
        if not types[k](doc[k]):
            raise Deny("bad_type")
    for card in doc["cards"]:
        if type(card) is not dict:
            raise Deny("bad_type")
        for k in card:
            if k not in card_keys:
                raise Deny("unknown_key")
        for k in card_keys:
            if k not in card:
                raise Deny("missing_field")
        for k in card_keys:
            if not card_types[k](card[k]):
                raise Deny("bad_type")


def _digits(s):
    value = 0
    for ch in s:
        value = value * 10 + (ord(ch) - 48)
    return value


def parse_rational(t):
    if not RAT_RE.fullmatch(t):
        raise Deny("bad_rational")
    num, _, den = t.partition("/")
    return Fraction(_digits(num), _digits(den) if den else 1)


def check_id(t):
    if not ID_RE.fullmatch(t):
        raise Deny("bad_id")


def check_counts(cards):
    if len(cards) == 0:
        raise Deny("empty_input")
    if len(cards) == 1:
        raise Deny("insufficient_candidates")
    if len(cards) > 16:
        raise Deny("count_cap")


def load_simulate(doc):
    check_shape(doc, SIM_SCHEMA, SIM_KEYS, SIM_TYPES, SIM_CARD_KEYS, SIM_CARD_TYPES)
    eta = parse_rational(doc["eta"])
    budget = parse_rational(doc["shortcut_budget"])
    cards = []
    for c in doc["cards"]:
        check_id(c["id"])
        cards.append((c["id"], c["kind"], parse_rational(c["falsify"]),
                      parse_rational(c["weight"])))
    check_counts(cards)
    if not (1 <= doc["steps"] <= 64 and 2 <= doc["group"] <= 16
            and 0 <= doc["gamma"] <= 4 and 1 <= doc["beta"] <= 4):
        raise Deny("count_cap")
    ids = [c[0] for c in cards]
    if len(set(ids)) != len(ids):
        raise Deny("duplicate_id")
    if doc["on_unmeasured"] != "HOLD":
        raise Deny("bad_on_unmeasured")
    if doc["rule"] not in ("promote", "nopo", "both"):
        raise Deny("domain_error")
    for _, kind, falsify, weight in cards:
        if kind not in KINDS or falsify > 1 or weight <= 0:
            raise Deny("domain_error")
    if not (0 < eta < 1) or not (0 <= budget <= 1):
        raise Deny("domain_error")
    return {"rule": doc["rule"], "cards": cards, "steps": doc["steps"], "eta": eta,
            "group": doc["group"], "gamma": doc["gamma"], "beta": doc["beta"],
            "budget": budget}


def load_gate(doc):
    check_shape(doc, GATE_SCHEMA, GATE_KEYS, GATE_TYPES, GATE_CARD_KEYS, GATE_CARD_TYPES)
    for c in doc["cards"]:
        check_id(c["id"])
    cards = doc["cards"]
    check_counts(cards)
    for c in cards:
        if not (0 <= c["checks"] <= 64):
            raise Deny("count_cap")
    ids = [c["id"] for c in cards]
    if len(set(ids)) != len(ids):
        raise Deny("duplicate_id")
    if doc["on_unmeasured"] != "HOLD":
        raise Deny("bad_on_unmeasured")
    if doc["rule"] not in ("promote", "nopo"):
        raise Deny("domain_error")
    for c in cards:
        if c["refuted"] < 0 or c["refuted"] > c["checks"]:
            raise Deny("domain_error")
    return {"rule": doc["rule"], "one_sided": doc["verifier_one_sided"],
            "cards": [(c["id"], c["checks"], c["refuted"], c["confirmed"]) for c in cards]}


# ---------------------------------------------------------------- arithmetic
def check_bits(values):
    for v in values:
        b = max(v.numerator.bit_length(), v.denominator.bit_length())
        if b > STATS["max_bits"]:
            STATS["max_bits"] = b
        if b > BIT_BUDGET:
            raise Deny("bit_budget_exceeded")


def to_grid(weights):
    """Normalize exactly, floor to 2^-64 units, hand leftovers out by largest remainder (ties: lowest index)."""
    total = sum(weights, Fraction(0))
    check_bits([total])
    exact = [w / total for w in weights]
    check_bits(exact)
    fl = [(x.numerator * ONE) // x.denominator for x in exact]
    left = ONE - sum(fl)
    order = sorted(range(len(weights)), key=lambda i: (-(exact[i] * ONE - fl[i]), i))
    for i in order[:left]:
        fl[i] += 1
    return fl


def support_weight(trials, s, group, gamma):
    """W = E[(c'/G)^gamma], c' ~ Bin(trials, s); Eq. 10 gives W = 1 when gamma = 0."""
    if gamma == 0:
        return Fraction(1)
    n = trials
    total = Fraction(0)
    for c in range(n + 1):
        total += comb(n, c) * s ** c * (1 - s) ** (n - c) * Fraction(c, group) ** gamma
    return total


def step(units, ref, fal, rule, eta, group, gamma, beta):
    pi = [Fraction(u, ONE) for u in units]
    s = sum((p * (1 - f) for p, f in zip(pi, fal)), Fraction(0))
    check_bits([s])
    if rule == "promote":
        w = [p * (1 + eta * ((1 - f) - s)) for p, f in zip(pi, fal)]
    else:
        big_w = support_weight(group - 1, s, group, gamma)
        check_bits([big_w])
        a = [Fraction(u ** beta, u ** beta + r ** beta) for u, r in zip(units, ref)]
        check_bits(a)
        w = [p * (1 - eta * f * big_w * aj) for p, f, aj in zip(pi, fal, a)]
    check_bits(w)
    return to_grid(w)


def simulate_units(cfg, rule):
    cards = cfg["cards"]
    units = to_grid([c[3] for c in cards])
    ref = list(units)
    fal = [c[2] for c in cards]
    for _ in range(cfg["steps"]):
        units = step(units, ref, fal, rule, cfg["eta"], cfg["group"], cfg["gamma"], cfg["beta"])
    return units


def fmt_share(u):
    q = u * 10 ** 6 // ONE
    return "%d.%06d" % (q // 10 ** 6, q % 10 ** 6)


def run_simulate(cfg):
    rules = ("promote", "nopo") if cfg["rule"] == "both" else (cfg["rule"],)
    cards = cfg["cards"]
    lines = []
    over = []
    for rule in rules:
        units = simulate_units(cfg, rule)
        for kind in KINDS:
            u = sum(x for x, c in zip(units, cards) if c[1] == kind)
            lines.append("%s %s=%d/2^64 (~%s)" % (rule, kind, u, fmt_share(u)))
        pure = sum(x for x, c in zip(units, cards) if c[1] == "shortcut" and c[2] == 0)
        gen = sum(x for x, c in zip(units, cards) if c[1] == "genuine")
        lines.append("%s pure_minus_genuine_units=%d" % (rule, pure - gen))
        sh = sum(x for x, c in zip(units, cards) if c[1] == "shortcut")
        if Fraction(sh, ONE) > cfg["budget"]:
            over.append(rule)
    findings = ["shortcut_over_budget rule=" + r for r in over]
    if any(c[1] == "shortcut" and c[2] == 0 for c in cards):
        findings.append("unrefutable_shortcut")
    if any(c[1] == "genuine" and c[2] > 0 for c in cards):
        findings.append("verifier_not_one_sided")
    verdict = "ESCALATE" if over else ("HOLD" if findings else "HEALTHY")
    return [verdict] + lines + findings


def gate_actions(rule, one_sided, cards):
    acts = []
    for _, checks, refuted, confirmed in cards:
        if checks == 0:
            acts.append("unmeasured")
        elif refuted >= 1:
            acts.append("retire" if one_sided else "negative_not_trusted")
        elif confirmed:
            acts.append("promote")
        else:
            acts.append("promote_unconfirmed" if rule == "promote" else "hold")
    support = sum(1 for _, checks, refuted, _ in cards if refuted == 0)
    if rule == "nopo" and support == 0:
        acts = ["no_support" if a == "retire" else a for a in acts]
    if "promote_unconfirmed" in acts:
        verdict = "ESCALATE"
    elif any(a in ("hold", "unmeasured", "negative_not_trusted", "no_support") for a in acts):
        verdict = "HOLD"
    else:
        verdict = "HEALTHY"
    return verdict, acts, support


def run_gate(cfg):
    verdict, acts, support = gate_actions(cfg["rule"], cfg["one_sided"], cfg["cards"])
    lines = [verdict]
    for (cid, _, _, _), a in zip(cfg["cards"], acts):
        lines.append("%s %s" % (cid, a))
    lines.append("support=%d/%d" % (support, len(cfg["cards"])))
    return lines


# ---------------------------------------------------------------- CLI
def evaluate(argv):
    if len(argv) != 2 or argv[0] not in ("simulate", "gate"):
        raise Deny("bad_argv")
    doc = decode(read_input(argv[1]))
    if argv[0] == "simulate":
        return run_simulate(load_simulate(doc))
    return run_gate(load_gate(doc))


def main(argv, out, err):
    try:
        lines = evaluate(argv)
    except Deny as d:
        err.write("DENY %s: %s\n" % (d.code, DENY_DETAIL[d.code]))
        return 2
    out.write("\n".join(lines) + "\n")
    return 0 if lines[0] == "HEALTHY" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr))
