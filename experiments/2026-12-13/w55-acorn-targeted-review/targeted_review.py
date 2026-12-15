"""w55 targeted review gate: a clean-room, stdlib-only toy (exact fractions decide every verdict).

Usage: python3 -B targeted_review.py rank|simulate FILE
Exit 0 HEALTHY, 1 HOLD or ESCALATE, 2 DENY (empty stdout, one fixed ASCII stderr line).
The gains are a quadratic targeted gain (EIG surrogate), not Shannon entropy gains.
"""
import json
import math
import os
import re
import stat
import sys
from fractions import Fraction as F

sys.dont_write_bytecode = True

MAX_BYTES = 65536
MAX_DEPTH = 6
BIT_BUDGET = 8192
GRID_LCM_CAP = 100
CAPS = {"grid": (2, 21), "bins": (2, 8), "items": (2, 24), "budget": (1, 5), "ring_cap": (1, 3), "seed": (0, 2**31 - 1)}
ID_RE = re.compile(r"[a-z][a-z0-9_-]{0,31}", re.ASCII)
RAT_RE = re.compile(r"(0|[1-9][0-9]{0,2})(/[1-9][0-9]{0,2})?", re.ASCII)
TOP = {"rank": ["schema", "grid", "prior", "bins", "items", "threshold", "alpha", "policy", "budget", "ring_cap", "seed", "on_unmeasured"],
       "simulate": ["schema", "grid", "prior", "bins", "items", "threshold", "alpha", "budget", "ring_cap", "seed", "stop_on_decision", "on_unmeasured"]}
SCHEMA = {"rank": "w55-rank/1", "simulate": "w55-simulate/1"}
POLICIES = ["target_vr", "theta_vr", "max_score", "uncertain", "random_lcg", "first_k"]
BIN_KEYS = ["id", "l1", "l0"]
ITEM_KEYS = {"rank": ["id", "ring", "bin", "review"], "simulate": ["id", "ring", "bin", "review", "truth"]}
RANK_FIELD = {"target_vr": "target_gain", "theta_vr": "theta_gain", "max_score": "score_bin",
              "uncertain": "distance_to_half", "random_lcg": "lcg_key", "first_k": "position"}

# Single authoritative DENY precedence table: first failing row wins (README must equal this).
PRECEDENCE = [
    ("bad_argv", "usage: targeted_review.py rank or simulate FILE"),
    ("io_error", "path is not a readable regular file"),
    ("input_too_large", "input exceeds 65536 bytes"),
    ("bom_rejected", "input starts with a UTF-8 BOM"),
    ("bad_utf8", "input is not strict UTF-8"),
    ("too_deep", "nesting depth exceeds 6"),
    ("non_finite", "NaN or Infinity literal"),
    ("duplicate_key", "an object repeats a key"),
    ("bad_json", "input is not valid JSON"),
    ("bad_schema", "top level is not an object with the expected schema"),
    ("unknown_key", "an object has a key outside the schema"),
    ("missing_field", "an object lacks a required key"),
    ("bad_type", "a value has the wrong JSON type"),
    ("bad_rational", "a rational string fails the grammar"),
    ("bad_id", "an id string fails the grammar"),
    ("empty_input", "items list is empty"),
    ("insufficient_candidates", "fewer than 2 items"),
    ("count_cap", "a size or integer is outside its cap"),
    ("duplicate_id", "an id is used twice"),
    ("unknown_ref", "an item refers to an undefined bin"),
    ("bad_enum", "a value is outside its enum"),
    ("bad_on_unmeasured", "on_unmeasured must be HOLD"),
    ("domain_error", "values are outside the model domain"),
    ("bit_budget_exceeded", "exact arithmetic exceeds the bit budget"),
]
DETAIL = dict(PRECEDENCE)


class Deny(Exception):
    """A DENY outcome. where is an internal path for tests and is never printed."""

    def __init__(self, code, where=""):
        super().__init__(code)
        self.code = code
        self.where = where


class FloatTok:
    """Marker for a JSON float; rejected later as bad_type."""


def depth_scan(text):
    d = mx = 0
    ins = esc = False
    for ch in text:
        if ins:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                ins = False
        elif ch == '"':
            ins = True
        elif ch in "[{":
            d += 1
            mx = max(mx, d)
        elif ch in "]}":
            d -= 1
    return mx


def _pairs(pairs):
    seen = set()
    for k, _ in pairs:
        if k in seen:
            raise Deny("duplicate_key", k)
        seen.add(k)
    return dict(pairs)


def _const(name):
    raise Deny("non_finite", name)


def load(argv):
    if len(argv) != 2 or argv[0] not in TOP:
        raise Deny("bad_argv")
    sub, path = argv
    try:
        st = os.stat(path)
    except (OSError, ValueError):
        raise Deny("io_error")
    if not stat.S_ISREG(st.st_mode):
        raise Deny("io_error")
    try:
        with open(path, "rb") as fh:
            data = fh.read(MAX_BYTES + 1)
    except OSError:
        raise Deny("io_error")
    if len(data) > MAX_BYTES:
        raise Deny("input_too_large")
    if data.startswith(b"\xef\xbb\xbf"):
        raise Deny("bom_rejected")
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Deny("bad_utf8")
    if depth_scan(text) > MAX_DEPTH:
        raise Deny("too_deep")
    try:
        doc = json.loads(text, object_pairs_hook=_pairs, parse_constant=_const, parse_float=lambda s: FloatTok())
    except Deny:
        raise
    except (ValueError, RecursionError):
        raise Deny("bad_json")
    return sub, doc


def _is_int(x):
    return type(x) is int


def _typ(x, kind, where):
    if isinstance(x, FloatTok):
        raise Deny("bad_type", where)
    ok = {"int": _is_int(x), "str": type(x) is str, "list": type(x) is list, "obj": type(x) is dict}[kind]
    if not ok:
        raise Deny("bad_type", where)


def _keys(o, keys, where):
    for k in o:
        if k not in keys:
            raise Deny("unknown_key", where + "." + k)
    for k in keys:
        if k not in o:
            raise Deny("missing_field", where + "." + k)


def _rat(s, where):
    if not RAT_RE.fullmatch(s):
        raise Deny("bad_rational", where)
    return F(s)


def _id(s, where):
    if not ID_RE.fullmatch(s):
        raise Deny("bad_id", where)
    return s


def validate(sub, doc):
    if type(doc) is not dict:
        raise Deny("bad_schema", "$")
    if doc.get("schema") != SCHEMA[sub]:
        raise Deny("bad_schema", "$.schema")
    _keys(doc, TOP[sub], "$")
    for k in TOP[sub]:
        v = doc[k]
        if k in ("grid", "prior", "bins", "items"):
            _typ(v, "list", k)
            for i, e in enumerate(v):
                if k in ("grid", "prior"):
                    _typ(e, "str", "%s[%d]" % (k, i))
                else:
                    _typ(e, "obj", "%s[%d]" % (k, i))
                    keys = BIN_KEYS if k == "bins" else ITEM_KEYS[sub]
                    _keys(e, keys, "%s[%d]" % (k, i))
                    for kk in keys:
                        _typ(e[kk], "str", "%s[%d].%s" % (k, i, kk))
        elif k in ("budget", "ring_cap", "seed"):
            _typ(v, "int", k)
        elif k == "stop_on_decision":
            if type(v) is not bool:
                raise Deny("bad_type", k)
        else:
            _typ(v, "str", k)
    grid = [_rat(s, "grid[%d]" % i) for i, s in enumerate(doc["grid"])]
    prior = [_rat(s, "prior[%d]" % i) for i, s in enumerate(doc["prior"])]
    bins = []
    for i, b in enumerate(doc["bins"]):
        bins.append((_id(b["id"], "bins[%d].id" % i), _rat(b["l1"], "bins[%d].l1" % i), _rat(b["l0"], "bins[%d].l0" % i)))
    items = []
    for i, it in enumerate(doc["items"]):
        items.append({"id": _id(it["id"], "items[%d].id" % i), "ring": _id(it["ring"], "items[%d].ring" % i),
                      "bin": _id(it["bin"], "items[%d].bin" % i), "review": it["review"], "truth": it.get("truth")})
    thr = _rat(doc["threshold"], "threshold")
    alpha = _rat(doc["alpha"], "alpha")
    if len(items) == 0:
        raise Deny("empty_input", "items")
    if len(items) == 1:
        raise Deny("insufficient_candidates", "items")
    for name, n in (("grid", len(grid)), ("bins", len(bins)), ("items", len(items))):
        lo, hi = CAPS[name]
        if not lo <= n <= hi:
            raise Deny("count_cap", name)
    for name in ("budget", "ring_cap", "seed"):
        lo, hi = CAPS[name]
        if not lo <= doc[name] <= hi:
            raise Deny("count_cap", name)
    if math.lcm(*[g.denominator for g in grid]) > GRID_LCM_CAP:
        raise Deny("count_cap", "grid lcm")
    ids = [b[0] for b in bins] + [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        raise Deny("duplicate_id")
    binmap = {b[0]: i for i, b in enumerate(bins)}
    for i, it in enumerate(items):
        if it["bin"] not in binmap:
            raise Deny("unknown_ref", "items[%d].bin" % i)
        if it["review"] not in ("none", "present", "absent"):
            raise Deny("bad_enum", "items[%d].review" % i)
        if sub == "simulate" and it["truth"] not in ("present", "absent"):
            raise Deny("bad_enum", "items[%d].truth" % i)
    if sub == "rank" and doc["policy"] not in POLICIES:
        raise Deny("bad_enum", "policy")
    if doc["on_unmeasured"] != "HOLD":
        raise Deny("bad_on_unmeasured")
    if len(prior) != len(grid):
        raise Deny("domain_error", "prior length")
    if any(not 0 <= g <= 1 for g in grid) or any(grid[i] >= grid[i + 1] for i in range(len(grid) - 1)):
        raise Deny("domain_error", "grid")
    if not any(0 < g < 1 for g in grid):
        raise Deny("domain_error", "grid interior")
    if any(p <= 0 for p in prior) or sum(prior) != 1:
        raise Deny("domain_error", "prior")
    if any(not (0 < x <= 1) for _, a, b in bins for x in (a, b)) or sum(b[1] for b in bins) != 1 or sum(b[2] for b in bins) != 1:
        raise Deny("domain_error", "bins")
    if any(bins[i][1] * bins[i + 1][2] >= bins[i + 1][1] * bins[i][2] for i in range(len(bins) - 1)):
        raise Deny("domain_error", "bins ratio order")
    if not 0 < thr < 1 or not 0 < alpha < F(1, 2):
        raise Deny("domain_error", "threshold/alpha")
    if sub == "simulate":
        for i, it in enumerate(items):
            if it["review"] != "none" and it["review"] != it["truth"]:
                raise Deny("domain_error", "items[%d]" % i)
    for it in items:
        it["b"] = binmap[it["bin"]]
    return {"grid": grid, "prior": prior, "bins": bins, "items": items, "thr": thr, "alpha": alpha,
            "policy": doc.get("policy"), "budget": doc["budget"], "ring_cap": doc["ring_cap"], "seed": doc["seed"],
            "stop": doc.get("stop_on_decision", True)}


STATS = {"max_bits": 0}


def chk(x):
    b = max(x.numerator.bit_length(), x.denominator.bit_length())
    if b > STATS["max_bits"]:
        STATS["max_bits"] = b
    if b > BIT_BUDGET:
        raise Deny("bit_budget_exceeded")
    return x


def factor(g, l1, l0, r):
    if r == "present":
        return chk(g * l1)
    if r == "absent":
        return chk((1 - g) * l0)
    return chk(g * l1 + (1 - g) * l0)


def posterior(m, reviewed):
    w = []
    for g, p in zip(m["grid"], m["prior"]):
        x = p
        for i, it in enumerate(m["items"]):
            _, l1, l0 = m["bins"][it["b"]]
            x = chk(x * factor(g, l1, l0, reviewed.get(i, "none")))
        w.append(x)
    z = chk(sum(w))
    return [chk(x / z) for x in w]


def q_list(m, i):
    _, l1, l0 = m["bins"][m["items"][i]["b"]]
    return [chk((g * l1) / (g * l1 + (1 - g) * l0)) for g in m["grid"]]


def vr_gain(post, q, phi):
    """Var_f(E[phi | D, f]) for a binary label f with P(f=1 | theta) = q(theta)."""
    p1 = chk(sum(p * qq for p, qq in zip(post, q)))
    if p1 == 0 or p1 == 1:
        return p1, F(0)
    e = chk(sum(p * v for p, v in zip(post, phi)))
    e1 = chk(sum(p * qq * v for p, qq, v in zip(post, q, phi)) / p1)
    e0 = chk(sum(p * (1 - qq) * v for p, qq, v in zip(post, q, phi)) / (1 - p1))
    return p1, chk(p1 * chk((e1 - e) ** 2) + (1 - p1) * chk((e0 - e) ** 2))


def target_vr(m, post, i):
    phi = [1 if g > m["thr"] else 0 for g in m["grid"]]
    return vr_gain(post, q_list(m, i), phi)[1]


def theta_vr(m, post, i):
    return vr_gain(post, q_list(m, i), m["grid"])[1]


def p_present(m, post, i):
    return chk(sum(p * qq for p, qq in zip(post, q_list(m, i))))


def variance(m, post):
    mean = chk(sum(p * g for p, g in zip(post, m["grid"])))
    return mean, chk(sum(p * chk((g - mean) ** 2) for p, g in zip(post, m["grid"])))


def lcg_keys(seed, n):
    """x <- (1103515245*x + 12345) mod 2^31; the first key is LCG(seed)."""
    x = seed
    keys = []
    for _ in range(n):
        x = (1103515245 * x + 12345) % (2**31)
        keys.append(x)
    return keys


def p_above(m, post):
    return chk(sum(p for p, g in zip(post, m["grid"]) if g > m["thr"]))


def gate(m, post):
    hi = p_above(m, post)
    if hi >= 1 - m["alpha"]:
        return "ESCALATE", "rate_above_threshold", hi
    if hi <= m["alpha"]:
        return "HEALTHY", "rate_at_or_below_threshold", hi
    return "HOLD", "undecided", hi


def pick(m, post, reviewed, policy, used_by_ring):
    """Returns (index, printed key) or (None, None). Ties go to the lowest item index."""
    cand = [i for i, it in enumerate(m["items"]) if i not in reviewed and used_by_ring.get(it["ring"], 0) < m["ring_cap"]]
    if not cand:
        return None, None
    if policy == "first_k":
        return cand[0], F(cand[0])
    if policy == "random_lcg":
        keys = lcg_keys(m["seed"], len(m["items"]))
        best = min(cand, key=lambda i: (keys[i], i))
        return best, F(keys[best])
    if policy == "max_score":
        best = max(cand, key=lambda i: (m["items"][i]["b"], -i))
        return best, None
    if policy == "uncertain":
        dist = {i: abs(p_present(m, post, i) - F(1, 2)) for i in cand}
        best = min(cand, key=lambda i: (dist[i], i))
        return best, dist[best]
    fn = target_vr if policy == "target_vr" else theta_vr
    keys = {i: fn(m, post, i) for i in cand}
    best = max(cand, key=lambda i: (keys[i], -i))
    return best, keys[best]


def initial_reviewed(m):
    return {i: it["review"] for i, it in enumerate(m["items"]) if it["review"] != "none"}


def run_rank(m):
    rv = initial_reviewed(m)
    post = posterior(m, rv)
    v, why, hi = gate(m, post)
    plan = []
    ring = {}
    fake = dict(rv)
    pol = m["policy"]
    for _ in range(m["budget"]):
        i, key = pick(m, post, fake, pol, ring)
        if i is None:
            break
        it = m["items"][i]
        fake[i] = "planned"
        ring[it["ring"]] = ring.get(it["ring"], 0) + 1
        val = it["bin"] if pol == "max_score" else str(key)
        plan.append("review %s ring=%s %s=%s" % (it["id"], it["ring"], RANK_FIELD[pol], val))
    return v, ["%s %s" % (v, why), "p_above=%s" % hi] + plan


def simulate_policy(m, pol):
    rv = initial_reviewed(m)
    post = posterior(m, rv)
    used = 0
    ring = {}
    v, why, hi = gate(m, post)
    while used < m["budget"] and not (m["stop"] and v != "HOLD"):
        i, key = pick(m, post, rv, pol, ring)
        if i is None:
            if v == "HOLD":
                why = "ring_caps_or_pool_exhausted"
            break
        if pol in ("target_vr", "theta_vr") and key == 0:
            break
        rv[i] = m["items"][i]["truth"]
        used += 1
        r = m["items"][i]["ring"]
        ring[r] = ring.get(r, 0) + 1
        post = posterior(m, rv)
        v, why, hi = gate(m, post)
    if v == "HOLD" and why == "undecided":
        why = "budget_exhausted"
    mean, var = variance(m, post)
    return v, why, used, hi, mean, var


def top_verdict(res):
    e = res["target_vr"]
    if e[0] == "HOLD":
        return "HOLD", e[1]
    if any(res[p][0] not in ("HOLD", e[0]) for p in POLICIES):
        return "ESCALATE", "policies_disagree"
    return e[0], e[1]


def run_simulate(m):
    res = {p: simulate_policy(m, p) for p in POLICIES}
    verdict = top_verdict(res)
    out = ["%s %s" % verdict]
    for p in POLICIES:
        v, why, used, hi, mean, var = res[p]
        out.append("%s verdict=%s reason=%s reviews=%d p_above=%s mean=%s var=%s" % (p, v, why, used, hi, mean, var))
    return verdict[0], out


def main(argv, out=None, err=None):
    out = out or sys.stdout
    err = err or sys.stderr
    try:
        sub, doc = load(argv)
        m = validate(sub, doc)
        v, lines = run_rank(m) if sub == "rank" else run_simulate(m)
    except Deny as d:
        err.write("DENY %s: %s\n" % (d.code, DETAIL[d.code]))
        return 2
    out.write("\n".join(lines) + "\n")
    return 0 if v == "HEALTHY" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
