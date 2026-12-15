#!/usr/bin/env python3
"""w53-test-driven-selector: exact-Fraction toy selector, SNR check and ambiguity gauge.

Clean-room stdlib toy. Idea source: arXiv 2602.06098 (CC BY 4.0), NeurIPS 2026
spotlight (per arXiv Comments) 149483. No code copied from any author repository.

Usage: python3 -B tds.py select|snr|ambiguity <input.json>
Exit codes: 0 HEALTHY, 1 HOLD or ESCALATE, 2 DENY (empty stdout, one stderr line).
"""
import json
import re
import sys
from fractions import Fraction

MAX_BYTES = 65536
MAX_DEPTH = 6
CAP_N = 64
CAP_W = 64
CAP_M_SNR = 1000
CAP_M_GRID = 64
CAP_TESTS = 16
CAP_Z = 64
CAP_STR = 64
BIG_BITS = 13000
BIT_BUDGET = 1 << 18

SCHEMAS = {"select": "w53-select/1", "snr": "w53-snr/1", "ambiguity": "w53-ambiguity/1"}
REQUIRED = {
    "select": ("schema", "candidates", "on_unmeasured"),
    "snr": ("schema", "m", "z_dist", "on_unmeasured"),
    "ambiguity": ("schema", "window", "threshold", "converged", "on_unmeasured"),
}
OPTIONAL = {"select": (), "snr": ("claimed_ratio",), "ambiguity": ()}
ITEM_KEYS = ("id", "outputs")
Z_KEYS = ("z", "p")

DENY_DETAIL = {
    "input_too_large": "input exceeds 65536 bytes",
    "bom_rejected": "leading UTF-8 byte order mark is rejected",
    "bad_utf8": "input is not valid UTF-8",
    "too_deep": "nesting depth exceeds 6",
    "bad_json": "input is not valid JSON",
    "non_finite": "non-finite number (NaN or Infinity)",
    "duplicate_key": "duplicate object key",
    "bad_schema": "top level must be an object with the expected schema tag",
    "unknown_key": "unknown key",
    "missing_field": "required field missing",
    "bad_type": "field has the wrong JSON type",
    "bad_number": "rational string does not match the strict a/b grammar",
    "bad_id": "id does not match [A-Za-z0-9._-]{1,32}",
    "bad_on_unmeasured": "on_unmeasured must be HOLD",
    "over_cap": "a deterministic size cap is exceeded",
    "empty_input": "empty candidates, window, z_dist or outputs",
    "insufficient_candidates": "need at least 2 candidates or window entries",
    "empty_suite": "a test suite has 0 tests",
    "dim_mismatch": "unequal suite count or suite sizes",
    "duplicate_id": "duplicate id",
    "bad_probability": "probability, z, m or threshold out of range",
    "bad_usage": "usage: tds.py select|snr|ambiguity <input.json>",
    "unreadable_file": "input file cannot be read",
}
DENY_CODES = tuple(sorted(DENY_DETAIL))
ESCALATE_REASONS = ("claim_mismatch", "invariant_violated", "clarify_spec")

_SHAPE = re.compile(r"-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?")
_RATIONAL = re.compile(r"-?(0|[1-9][0-9]{0,29})(/[1-9][0-9]{0,29})?")
_ID = re.compile(r"[A-Za-z0-9._-]{1,32}")
_NON_FINITE_WORDS = ("nan", "inf", "infinity")


class Deny(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


class _FloatToken:
    __slots__ = ()


_FLOAT = _FloatToken()


class _NonFiniteHit(Exception):
    ...


class _DuplicateHit(Exception):
    ...


def _const_hook(_name):
    raise _NonFiniteHit()


def _pairs_hook(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise _DuplicateHit()
        out[k] = v
    return out


def _is_int(x):
    return type(x) is int


def _is_bool(x):
    return type(x) is bool


def _depth(text):
    """Deepest bracket nesting outside string literals, in one linear sweep.

    A string that never closes is read again as plain text from the character after
    its opening quote (once; the tail holds no closing quote, so no later string
    can start there either).
    """
    best = depth = 0
    in_str = esc = plain = False
    mark = None
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        i += 1
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"' and not plain:
            in_str = True
            mark = (i, depth, best)
        elif ch in "[{":
            depth += 1
            if depth > best:
                best = depth
        elif ch in "]}":
            depth -= 1
        if i == n and in_str:
            i, depth, best = mark
            in_str = esc = False
            plain = True
    return best


def _has_float(x):
    if x is _FLOAT:
        return True
    if type(x) is list:
        return any(_has_float(v) for v in x)
    if type(x) is dict:
        return any(_has_float(v) for v in x.values())
    return False


def check_number(s):
    """Number stage: non_finite words first, then the strict ASCII shape."""
    if s.lower().lstrip("+-") in _NON_FINITE_WORDS:
        raise Deny("non_finite")
    if not _SHAPE.fullmatch(s) or s.split("/")[0] == "-0":
        raise Deny("bad_number")


def check_digits(s):
    """over_cap stage: at most 30 digits in numerator and denominator."""
    if not _RATIONAL.fullmatch(s):
        raise Deny("over_cap")


def to_fraction(s):
    num, _, den = s.partition("/")
    return Fraction(int(num), int(den) if den else 1)


def fmt(q):
    if isinstance(q, Fraction) and (q.numerator.bit_length() > BIG_BITS or q.denominator.bit_length() > BIG_BITS):
        return "huge:%db/%db" % (q.numerator.bit_length(), q.denominator.bit_length())
    return str(q)


def decode(raw):
    if len(raw) > MAX_BYTES:
        raise Deny("input_too_large")
    if raw.startswith(b"\xef\xbb\xbf"):
        raise Deny("bom_rejected")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Deny("bad_utf8") from None
    if _depth(text) > MAX_DEPTH:
        raise Deny("too_deep")
    try:
        return json.loads(text, parse_constant=_const_hook, parse_float=lambda _s: _FLOAT,
                          object_pairs_hook=_pairs_hook)
    except _NonFiniteHit:
        raise Deny("non_finite") from None
    except _DuplicateHit:
        raise Deny("duplicate_key") from None
    except ValueError:
        raise Deny("bad_json") from None


def _items(sub, d):
    if sub == "select":
        return d.get("candidates")
    if sub == "ambiguity":
        return d.get("window")
    return d.get("z_dist")


def validate(sub, d):
    """DENY stages in fixed first-failure order (see README)."""
    if type(d) is not dict or d.get("schema") != SCHEMAS[sub]:
        raise Deny("bad_schema")
    known = set(REQUIRED[sub]) | set(OPTIONAL[sub])
    item_keys = Z_KEYS if sub == "snr" else ITEM_KEYS
    items = _items(sub, d)
    dict_items = [x for x in items if type(x) is dict] if type(items) is list else []
    if set(d) - known or any(set(x) - set(item_keys) for x in dict_items):
        raise Deny("unknown_key")
    if any(k not in d for k in REQUIRED[sub]) or any(k not in x for x in dict_items for k in item_keys):
        raise Deny("missing_field")
    _check_types(sub, d)
    _check_values(sub, d)
    _check_caps(sub, d)
    _check_shape(sub, d)


def _check_types(sub, d):
    if _has_float(d) or type(d["on_unmeasured"]) is not str:
        raise Deny("bad_type")
    items = _items(sub, d)
    if type(items) is not list or any(type(x) is not dict for x in items):
        raise Deny("bad_type")
    if sub == "snr":
        if not _is_int(d["m"]):
            raise Deny("bad_type")
        for x in items:
            if type(x["z"]) is not str or type(x["p"]) is not str:
                raise Deny("bad_type")
        if "claimed_ratio" in d and type(d["claimed_ratio"]) is not str:
            raise Deny("bad_type")
        return
    if sub == "ambiguity" and (type(d["threshold"]) is not str or not _is_bool(d["converged"])):
        raise Deny("bad_type")
    for x in items:
        if type(x["id"]) is not str or type(x["outputs"]) is not list:
            raise Deny("bad_type")
        for suite in x["outputs"]:
            if type(suite) is not list:
                raise Deny("bad_type")
            for o in suite:
                if not (_is_int(o) or type(o) is str):
                    raise Deny("bad_type")


def _numbers(sub, d):
    if sub == "snr":
        out = []
        for x in d["z_dist"]:
            out += [x["z"], x["p"]]
        if "claimed_ratio" in d:
            out.append(d["claimed_ratio"])
        return out
    if sub == "ambiguity":
        return [d["threshold"]]
    return []


def _check_values(sub, d):
    for s in _numbers(sub, d):
        check_number(s)
    if sub != "snr":
        for x in _items(sub, d):
            if not _ID.fullmatch(x["id"]):
                raise Deny("bad_id")
    if d["on_unmeasured"] != "HOLD":
        raise Deny("bad_on_unmeasured")


def _check_caps(sub, d):
    items = _items(sub, d)
    if sub == "snr":
        if d["m"] > CAP_M_SNR or len(items) > CAP_Z:
            raise Deny("over_cap")
    else:
        if len(items) > (CAP_N if sub == "select" else CAP_W):
            raise Deny("over_cap")
        for x in items:
            if len(x["outputs"]) > CAP_M_GRID:
                raise Deny("over_cap")
            for suite in x["outputs"]:
                if len(suite) > CAP_TESTS:
                    raise Deny("over_cap")
                if any(type(o) is str and len(o) > CAP_STR for o in suite):
                    raise Deny("over_cap")
    for s in _numbers(sub, d):
        check_digits(s)


def _check_shape(sub, d):
    items = _items(sub, d)
    if not items or (sub != "snr" and any(not x["outputs"] for x in items)):
        raise Deny("empty_input")
    if sub == "snr":
        _check_probability(d)
        return
    if len(items) < 2:
        raise Deny("insufficient_candidates")
    if any(len(suite) == 0 for x in items for suite in x["outputs"]):
        raise Deny("empty_suite")
    shape = [len(s) for s in items[0]["outputs"]]
    if any([len(s) for s in x["outputs"]] != shape for x in items):
        raise Deny("dim_mismatch")
    ids = [x["id"] for x in items]
    if len(set(ids)) != len(ids):
        raise Deny("duplicate_id")
    if sub == "ambiguity":
        thr = to_fraction(d["threshold"])
        if not 0 < thr < 1:
            raise Deny("bad_probability")


def snr_bit_cost(m, zdist):
    """Bits of the largest power the snr formulas build: m times the wider part of mu."""
    mu = sum((p * z for z, p in zdist), Fraction(0))
    return m * max(mu.numerator.bit_length(), mu.denominator.bit_length())


def _check_probability(d):
    if d["m"] < 1:
        raise Deny("bad_probability")
    seen = set()
    total = Fraction(0)
    zdist = []
    for x in d["z_dist"]:
        z, p = to_fraction(x["z"]), to_fraction(x["p"])
        if not 0 <= z <= 1 or p <= 0 or z in seen:
            raise Deny("bad_probability")
        seen.add(z)
        total += p
        zdist.append((z, p))
    if total != 1:
        raise Deny("bad_probability")
    if snr_bit_cost(d["m"], zdist) > BIT_BUDGET:
        raise Deny("over_cap")


# ---------------------------------------------------------------- select

def _soft_from_counts(counts, sizes, n):
    """Def 3.1 with s = 1: mean over suites of per-suite agreement fractions."""
    total = Fraction(0)
    for a, k in zip(counts, sizes):
        total += Fraction(a, k)
    return total / (len(sizes) * n)


def _rep(members, ids):
    return members[0]


def _first(top, classes, ids):
    return top[0]


def behaviour_classes(outs):
    groups = {}
    for i, o in enumerate(outs):
        groups.setdefault(tuple(tuple(s) for s in o), []).append(i)
    return list(groups.values())


def select_eval(cands):
    ids = [c["id"] for c in cands]
    outs = [c["outputs"] for c in cands]
    n = len(outs)
    sizes = [len(s) for s in outs[0]]
    m = len(sizes)
    counts = [[0] * m for _ in range(n)]
    for j in range(m):
        for t in range(sizes[j]):
            bucket = {}
            for i in range(n):
                v = outs[i][j][t]
                bucket[v] = bucket.get(v, 0) + 1
            for i in range(n):
                counts[i][j] += bucket[outs[i][j][t]]
    soft = [_soft_from_counts(counts[i], sizes, n) for i in range(n)]
    classes = behaviour_classes(outs)
    hard = [Fraction(0)] * n
    for mem in classes:
        for i in mem:
            hard[i] = Fraction(len(mem), n)
    soft_cls = [soft[mem[0]] for mem in classes]
    hard_cls = [hard[mem[0]] for mem in classes]
    top = [ci for ci, s in enumerate(soft_cls) if s == max(soft_cls)]
    htop = [ci for ci, h in enumerate(hard_cls) if h == max(hard_cls)]
    reasons = set()
    if m == 1:
        reasons.add("single_suite")
    if len(classes) == 1:
        reasons.add("all_equivalent")
    informative = any(len(mem) >= 2 for mem in classes)
    if not informative:
        reasons.add("hard_uninformative")
    n_soft_top = len(top)
    if n_soft_top > 1:
        reasons.add("tie_at_top")
    if informative and len(htop) > 1:
        reasons.add("hard_tie_at_top")
    sw = _first(top, classes, ids)
    hw = _first(htop, classes, ids)
    if len(top) == 1 and len(htop) == 1 and informative and sw != hw:
        reasons.add("estimators_disagree")
    fields = {
        "candidates": n,
        "suites": m,
        "classes": len(classes),
        "soft_winner": ids[_rep(classes[sw], ids)],
        "soft_score": fmt(soft_cls[sw]),
        "hard_winner": ids[_rep(classes[hw], ids)],
        "hard_score": fmt(hard_cls[hw]),
        "top_class_size": len(classes[sw]),
        "tie_at_top": ",".join(ids[_rep(classes[ci], ids)] for ci in top) if len(top) > 1 else "none",
        "soft_scores": ",".join("%s:%s" % (ids[i], fmt(soft[i])) for i in range(n)),
        "hard_scores": ",".join("%s:%s" % (ids[i], fmt(hard[i])) for i in range(n)),
    }
    return reasons, fields


# ---------------------------------------------------------------- snr

def snr_stats(m, zdist):
    """Exact Thm 3.10 quantities for m i.i.d. suites with per-suite score Z."""
    mu = sum((p * z for z, p in zdist), Fraction(0))
    var = sum((p * z * z for z, p in zdist), Fraction(0)) - mu * mu
    p1 = sum((p for z, p in zdist if z == 1), Fraction(0))
    soft = m * mu * mu / var if var != 0 else None
    q = p1 ** m
    hard = q / (1 - q) if 0 < q < 1 else None
    ratio = soft / hard if soft is not None and hard is not None else None
    bound = m * (1 / mu) ** (m - 1) * (1 - mu ** m) / (1 - mu) if 0 < mu < 1 else None
    return {"m": m, "mu": mu, "var_z": var, "p1": p1, "soft_snr": soft, "hard_snr": hard,
            "ratio": ratio, "bound": bound}


def snr_judge(st, claimed):
    """Reasons from exact stats; invariant_violated is reachable only by injected stats."""
    m, mu, ratio, bound = st["m"], st["mu"], st["ratio"], st["bound"]
    reasons = set()
    if not 0 < mu < 1:
        reasons.add("mu_out_of_range")
    if st["p1"] == 0:
        reasons.add("hard_snr_zero")
    if ratio is not None:
        if not ratio > 1:
            reasons.add("no_strict_gain")
        if bound is None or ratio < bound or bound < m * m:
            reasons.add("invariant_violated")
    if claimed is not None and (ratio is None or claimed != ratio):
        reasons.add("claim_mismatch")
    return reasons


def snr_eval(d):
    m = d["m"]
    zdist = [(to_fraction(x["z"]), to_fraction(x["p"])) for x in d["z_dist"]]
    claimed = to_fraction(d["claimed_ratio"]) if "claimed_ratio" in d else None
    st = snr_stats(m, zdist)
    reasons = snr_judge(st, claimed)
    u = lambda v: "undefined" if v is None else fmt(v)
    fields = {k: u(st[k]) for k in ("mu", "var_z", "p1", "soft_snr", "hard_snr", "ratio", "bound")}
    fields["m"] = m
    fields["m_squared"] = m * m
    fields["ratio_minus_m_squared"] = u(None if st["ratio"] is None else st["ratio"] - m * m)
    if claimed is not None:
        fields["claimed_ratio"] = fmt(claimed)
    return reasons, fields


# ---------------------------------------------------------------- ambiguity

def ambiguity_eval(d):
    window = d["window"]
    w = len(window)
    sizes = [len(mem) for mem in behaviour_classes([x["outputs"] for x in window])]
    thr = to_fraction(d["threshold"])
    same = sum(s * (s - 1) // 2 for s in sizes)
    pairs = w * (w - 1) // 2
    delta = 1 - Fraction(same, pairs)
    reasons = set()
    if not d["converged"]:
        reasons.add("not_converged")
    elif delta > thr:
        reasons.add("clarify_spec")
    fields = {"window": w, "classes": len(sizes), "equivalent_pairs": same, "pairs": pairs,
              "delta_hat": fmt(delta), "threshold": fmt(thr),
              "converged": "true" if d["converged"] else "false",
              "caveat": "equivalence_on_observed_tests_only"}
    return reasons, fields


# ---------------------------------------------------------------- CLI

def verdict_of(reasons):
    if any(r in reasons for r in ESCALATE_REASONS):
        return "ESCALATE"
    return "HOLD" if reasons else "HEALTHY"


def evaluate(sub, raw):
    """Return (exit_code, stdout, stderr) for subcommand sub on input bytes raw."""
    try:
        d = decode(raw)
        validate(sub, d)
    except Deny as e:
        return 2, "", "DENY %s: %s\n" % (e.code, DENY_DETAIL[e.code])
    if sub == "select":
        reasons, fields = select_eval(d["candidates"])
    elif sub == "snr":
        reasons, fields = snr_eval(d)
    else:
        reasons, fields = ambiguity_eval(d)
    fields["reasons"] = ",".join(sorted(reasons)) if reasons else "none"
    verdict = verdict_of(reasons)
    lines = [verdict] + ["%s=%s" % (k, fields[k]) for k in sorted(fields)]
    return (0 if verdict == "HEALTHY" else 1), "\n".join(lines) + "\n", ""


def run(argv):
    if len(argv) != 2 or argv[0] not in SCHEMAS:
        return 2, "", "DENY bad_usage: %s\n" % DENY_DETAIL["bad_usage"]
    try:
        with open(argv[1], "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
    except (OSError, ValueError):
        return 2, "", "DENY unreadable_file: %s\n" % DENY_DETAIL["unreadable_file"]
    return evaluate(argv[0], raw)


def main():
    code, out, err = run(sys.argv[1:])
    sys.stdout.write(out)
    sys.stderr.write(err)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
