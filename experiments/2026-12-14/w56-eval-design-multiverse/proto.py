"""W56 multiverse sensitivity gate (clean-room, stdlib only, exact Fractions for every verdict).

Expands our own evaluation design choices as a full grid over a FIXED SYNTHETIC score table,
gives each design cell exactly one conclusion, compares it with the baseline cell's conclusion
and counts flips. Conclusions are never combined across cells, designs or judges.
Run: python3 -B proto.py check FILE
"""
import errno, itertools, json, os, re, stat, sys
from fractions import Fraction as F

MAX_BYTES = 65536
MAX_DEPTH = 5
BIT_BUDGET = 32
MAX_CELLS = 4096
CAPS = {"items": (2, 64), "formats": (1, 4), "levels": (1, 6)}
DIMS = ["format", "scale", "threshold", "order", "sample_n", "rule"]  # canonical order = tie-break order
ORDERS = ["asc", "desc", "odd_first"]
RULES = ["rate_gap", "ratio_band", "mean_gap"]
ARMS = ["a", "b"]
TOP = ["schema", "formats", "items", "dims", "band", "ratio_floor", "healthy_max", "escalate_min", "on_unmeasured"]
ITEM_KEYS = ["id", "arm", "scores"]
DIM_KEYS = ["levels", "base"]
SCHEMA = "w56-multiverse/1"
ID_RE = re.compile(r"[a-z][a-z0-9_-]{0,31}", re.ASCII)
RAT_RE = re.compile(r"(0|[1-9][0-9]{0,2})(/[1-9][0-9]{0,2})?", re.ASCII)
INT_RE = re.compile(r"(0|[1-9][0-9]{0,3})", re.ASCII)
O_FLAGS = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW

# The single authoritative DENY precedence (D7): stages in check order, codes in check order within a stage.
# Shape and syntax stages follow walk order (see README). Source raise sites appear in this order too.
PRECEDENCE = [
    ("argv", ["bad_argv"]),
    ("open", ["not_regular_file", "io_error"]),
    ("size", ["input_too_large"]),
    ("bytes", ["bom_rejected", "bad_utf8"]),
    ("depth", ["too_deep"]),
    ("parse", ["non_finite", "bad_number", "duplicate_key", "bad_json"]),
    ("shape", ["bad_schema", "unknown_key", "missing_field", "bad_type"]),
    ("syntax", ["bad_rational", "bad_id"]),
    ("counts", ["empty_input", "count_cap", "grid_too_large"]),
    ("identity", ["duplicate_id", "unknown_ref", "bad_enum"]),
    ("policy", ["bad_on_unmeasured"]),
    ("domain", ["domain_error"]),
    ("arithmetic", ["bit_budget_exceeded"]),
]

# F1: one fixed printable-ASCII text per code; never any input-derived text.
DETAIL = {
    "bad_argv": "usage is: check FILE",
    "not_regular_file": "input is not a regular file",
    "io_error": "input could not be opened or read",
    "input_too_large": "input exceeds the byte cap",
    "bom_rejected": "byte order mark is refused",
    "bad_utf8": "input is not valid UTF-8",
    "too_deep": "nesting exceeds the depth cap",
    "non_finite": "non-finite number constant",
    "bad_number": "integer outside the integer grammar",
    "duplicate_key": "an object repeats a key",
    "bad_json": "input is not valid JSON",
    "bad_schema": "top level is not a w56-multiverse/1 object",
    "unknown_key": "an object has a key outside the schema",
    "missing_field": "an object lacks a required key",
    "bad_type": "a value has the wrong JSON type",
    "bad_rational": "a rational string breaks the grammar",
    "bad_id": "an id string breaks the grammar",
    "empty_input": "no items",
    "count_cap": "a list length is outside its cap",
    "grid_too_large": "design grid exceeds the cell cap",
    "duplicate_id": "an id or level repeats",
    "unknown_ref": "a reference is not declared",
    "bad_enum": "a value is outside its closed set",
    "bad_on_unmeasured": "on_unmeasured must be HOLD",
    "domain_error": "a value is outside its domain",
    "bit_budget_exceeded": "exact arithmetic exceeds the bit budget",
}


class Deny(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


class FloatTok:
    """Placeholder for a JSON float; rejected later as bad_type."""


# ---------------- stage: argv ----------------
def check_argv(argv):
    if len(argv) != 2 or argv[0] != "check":
        raise Deny("bad_argv")
    return argv[1]


# ---------------- stage: open (LOW-2) ----------------
def read_capped(path):
    """open(O_RDONLY|O_NONBLOCK|O_NOFOLLOW) -> fstat(fd) -> S_ISREG -> capped read on the same fd -> close."""
    try:
        fd = os.open(path, O_FLAGS)
    except OSError as e:
        if e.errno == errno.ELOOP:
            raise Deny("not_regular_file")
        raise Deny("io_error")
    except ValueError:
        raise Deny("io_error")
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise Deny("not_regular_file")
        chunks = []
        n = 0
        while n <= MAX_BYTES:
            b = os.read(fd, MAX_BYTES + 1 - n)
            if not b:
                break
            chunks.append(b)
            n += len(b)
        return b"".join(chunks)
    except (OSError, ValueError):
        raise Deny("io_error")
    finally:
        os.close(fd)


# ---------------- stages: size, bytes, depth ----------------
def check_size(data):
    if len(data) > MAX_BYTES:
        raise Deny("input_too_large")


def decode_bytes(data):
    if data.startswith(b"\xef\xbb\xbf"):
        raise Deny("bom_rejected")
    try:
        return data.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Deny("bad_utf8")


def depth_scan(text):
    """O(n), escape-aware; brackets inside strings are ignored."""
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


def check_depth(text):
    if depth_scan(text) > MAX_DEPTH:
        raise Deny("too_deep")


# ---------------- stage: parse (in-stream hooks) ----------------
def _const(name):
    raise Deny("non_finite")


def _int(s):
    if not INT_RE.fullmatch(s):
        raise Deny("bad_number")
    return int(s)  # only after the ASCII grammar matched


def _pairs(pairs):
    seen = set()
    for k, _ in pairs:
        if k in seen:
            raise Deny("duplicate_key")
        seen.add(k)
    return dict(pairs)


def _float(s):
    return FloatTok()


def parse_text(text):
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_constant=_const, parse_int=_int, parse_float=_float)
    except Deny:
        raise
    except (ValueError, RecursionError):
        raise Deny("bad_json")


def parse_bytes(data):
    check_size(data)
    text = decode_bytes(data)
    check_depth(text)
    return parse_text(text)


def load(argv):
    return parse_bytes(read_capped(check_argv(argv)))


# ---------------- stage: shape (walk order) ----------------
def _schema_gate(doc):
    if type(doc) is not dict:  # D6: a top-level non-object is bad_schema
        raise Deny("bad_schema")
    if doc.get("schema") != SCHEMA:
        raise Deny("bad_schema")


def _keys(o, keys):
    for k in o:  # unknown keys first, in input order
        if k not in keys:
            raise Deny("unknown_key")
    for k in keys:  # then missing fields, in schema order
        if k not in o:
            raise Deny("missing_field")


def _typ(x, kind):
    ok = {"int": type(x) is int, "str": type(x) is str, "list": type(x) is list, "obj": type(x) is dict}[kind]
    if not ok:
        raise Deny("bad_type")


LEVEL_KIND = {"format": "str", "scale": "int", "threshold": "str", "order": "str", "sample_n": "int", "rule": "str"}


def check_shape(doc):
    _schema_gate(doc)
    _keys(doc, TOP)
    for k in TOP:
        v = doc[k]
        if k == "formats":
            _typ(v, "list")
            for e in v:
                _typ(e, "str")
        elif k == "items":
            _typ(v, "list")
            for e in v:
                _typ(e, "obj")
                _keys(e, ITEM_KEYS)
                _typ(e["id"], "str")
                _typ(e["arm"], "str")
                _typ(e["scores"], "list")
                for s in e["scores"]:
                    _typ(s, "int")
        elif k == "dims":
            _typ(v, "obj")
            _keys(v, DIMS)
            for d in DIMS:
                o = v[d]
                _typ(o, "obj")
                _keys(o, DIM_KEYS)
                _typ(o["levels"], "list")
                for e in o["levels"]:
                    _typ(e, LEVEL_KIND[d])
                _typ(o["base"], LEVEL_KIND[d])
        else:
            _typ(v, "str")


# ---------------- stage: syntax (same walk order) ----------------
def _rat(s):
    if not RAT_RE.fullmatch(s):
        raise Deny("bad_rational")
    return F(s)


def _id(s):
    if not ID_RE.fullmatch(s):
        raise Deny("bad_id")
    return s


def check_syntax(doc):
    fmts = [_id(s) for s in doc["formats"]]
    items = [{"id": _id(e["id"]), "arm": e["arm"], "scores": e["scores"]} for e in doc["items"]]
    dims = {}
    for d in DIMS:
        o = doc["dims"][d]
        lv = o["levels"]
        base = o["base"]
        if d in ("format", "order", "rule"):
            lv = [_id(x) for x in lv]
            base = _id(base)
        elif d == "threshold":
            lv = [_rat(x) for x in lv]
            base = _rat(base)
        dims[d] = (lv, base)
    num = {k: _rat(doc[k]) for k in ("band", "ratio_floor", "healthy_max", "escalate_min")}
    return fmts, items, dims, num


# ---------------- stages: counts, identity, policy, domain ----------------
def check_counts(fmts, items, dims):
    if len(items) == 0:
        raise Deny("empty_input")
    lo, hi = CAPS["items"]
    if not lo <= len(items) <= hi:
        raise Deny("count_cap")
    lo, hi = CAPS["formats"]
    if not lo <= len(fmts) <= hi:
        raise Deny("count_cap")
    lo, hi = CAPS["levels"]
    for d in DIMS:
        if not lo <= len(dims[d][0]) <= hi:
            raise Deny("count_cap")
    cells = 1
    for d in DIMS:
        cells *= len(dims[d][0])
    if cells > MAX_CELLS:
        raise Deny("grid_too_large")


def check_identity(fmts, items, dims):
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        raise Deny("duplicate_id")
    if len(set(fmts)) != len(fmts):
        raise Deny("duplicate_id")
    for d in DIMS:
        if len(set(dims[d][0])) != len(dims[d][0]):
            raise Deny("duplicate_id")
    for x in dims["format"][0]:
        if x not in fmts:
            raise Deny("unknown_ref")
    for d in DIMS:
        if dims[d][1] not in dims[d][0]:
            raise Deny("unknown_ref")
    for it in items:
        if it["arm"] not in ARMS:
            raise Deny("bad_enum")
    for d, closed_set in (("order", ORDERS), ("rule", RULES)):
        for x in dims[d][0]:
            if x not in closed_set:
                raise Deny("bad_enum")


def check_policy(doc):
    if doc["on_unmeasured"] != "HOLD":
        raise Deny("bad_on_unmeasured")


def check_domain(fmts, items, dims, num):
    for it in items:
        if len(it["scores"]) != len(fmts) or any(not 0 <= s <= 100 for s in it["scores"]):
            raise Deny("domain_error")
    na = sum(1 for it in items if it["arm"] == "a")
    nb = len(items) - na
    if na == 0 or nb == 0:
        raise Deny("domain_error")
    if any(not 2 <= k <= 100 for k in dims["scale"][0]):
        raise Deny("domain_error")
    if any(not 0 <= t <= 1 for t in dims["threshold"][0]):
        raise Deny("domain_error")
    if any(not 1 <= n <= min(na, nb) for n in dims["sample_n"][0]):
        raise Deny("domain_error")
    if not 0 <= num["band"] < 1 or not 0 < num["ratio_floor"] <= 1:
        raise Deny("domain_error")
    if not 0 <= num["healthy_max"] < num["escalate_min"] <= 1:
        raise Deny("domain_error")


def validate(doc):
    check_shape(doc)
    fmts, items, dims, num = check_syntax(doc)
    check_counts(fmts, items, dims)
    check_identity(fmts, items, dims)
    check_policy(doc)
    check_domain(fmts, items, dims, num)
    return {"fmts": fmts, "items": items, "dims": dims, "band": num["band"], "rf": num["ratio_floor"],
            "hmax": num["healthy_max"], "emin": num["escalate_min"]}


# ---------------- stage: arithmetic (bit budget) ----------------
STATS = {"max_bits": 0}


def chk(x):
    x = F(x)
    b = max(x.numerator.bit_length(), x.denominator.bit_length())
    if b > STATS["max_bits"]:
        STATS["max_bits"] = b
    if b > BIT_BUDGET:
        raise Deny("bit_budget_exceeded")
    return x


def ordered(m, arm, order):
    xs = sorted((it for it in m["items"] if it["arm"] == arm), key=lambda it: it["id"])
    if order == "desc":
        xs = xs[::-1]
    elif order == "odd_first":
        xs = xs[1::2] + xs[0::2]  # 0-indexed: odd positions first
    return xs


def conclude(m, cell):
    """One design cell -> exactly one conclusion in {A, B, TIE, UNMEASURED}."""
    fmt, k, t, order, n, rule = cell
    j = m["fmts"].index(fmt)
    stats = {}
    for arm in ARMS:
        acc = 0
        tot = F(0)
        for it in ordered(m, arm, order)[:n]:
            v = chk(F((it["scores"][j] * k) // 101, k - 1))
            if v >= t:
                acc += 1
            tot = chk(tot + v)
        stats[arm] = (chk(F(acc, n)), chk(tot / n))
    (ra, ma), (rb, mb) = stats["a"], stats["b"]
    if rule == "ratio_band":
        hi = max(ra, rb)
        if hi == 0:
            return "UNMEASURED"
        if chk(min(ra, rb) / hi) >= m["rf"]:
            return "TIE"
        return "A" if ra > rb else "B"
    d = chk(ra - rb) if rule == "rate_gap" else chk(ma - mb)
    return "A" if d > m["band"] else "B" if d < -m["band"] else "TIE"


def differs(c, base):
    """A flip: a measured cell whose conclusion is not the baseline conclusion (A->TIE counts)."""
    return c != "UNMEASURED" and c != base


def reverses(c, base):
    """A reversal: A->B or B->A only."""
    return base in ("A", "B") and c in ("A", "B") and c != base


def analyse(m):
    lv = [m["dims"][d][0] for d in DIMS]
    base_idx = tuple(lv[i].index(m["dims"][d][1]) for i, d in enumerate(DIMS))
    idx_grid = list(itertools.product(*[range(len(x)) for x in lv]))
    concl = {ix: conclude(m, tuple(lv[i][ix[i]] for i in range(len(DIMS)))) for ix in idx_grid}
    base = concl[base_idx]
    others = [ix for ix in idx_grid if ix != base_idx]
    unmeasured = sum(1 for ix in others if concl[ix] == "UNMEASURED")
    measured = len(others) - unmeasured
    bm = base != "UNMEASURED"
    flips = sum(1 for ix in others if differs(concl[ix], base)) if bm else None
    revs = sum(1 for ix in others if reverses(concl[ix], base)) if bm else None
    sweep = {}
    for i, d in enumerate(DIMS):
        alts = [base_idx[:i] + (j,) + base_idx[i + 1:] for j in range(len(lv[i])) if j != base_idx[i]]
        sweep[d] = ((sum(1 for ix in alts if differs(concl[ix], base)) if bm else None), len(alts))
    pair = {}
    for i, d in enumerate(DIMS):
        fl = tot = skip = 0
        for ix in idx_grid:
            for j in range(ix[i] + 1, len(lv[i])):
                jx = ix[:i] + (j,) + ix[i + 1:]
                if "UNMEASURED" in (concl[ix], concl[jx]):
                    skip += 1
                    continue
                tot += 1
                fl += concl[ix] != concl[jx]
        pair[d] = (fl, tot, skip)
    return {"base": base, "cells": len(idx_grid), "measured": measured, "unmeasured": unmeasured,
            "flips": flips, "revs": revs, "sweep": sweep, "pair": pair}


def gate(m, res):
    base, measured, unmeasured, flips = res["base"], res["measured"], res["unmeasured"], res["flips"]
    rates = {d: (chk(F(f, t)) if t else None) for d, (f, t, _) in res["pair"].items()}
    rated = [d for d in DIMS if rates[d] is not None]
    top = max((rates[d] for d in rated), default=None)
    if top is None or top == 0:
        fragile, ties = "none", "none"
    else:
        tied = [d for d in rated if rates[d] == top]
        fragile, ties = tied[0], ",".join(tied)
    sweep_flips = sum(f for f, _ in res["sweep"].values()) if flips is not None else None
    rate = chk(F(flips, measured)) if measured and flips is not None else None
    full = base != "UNMEASURED" and unmeasured == 0
    if base == "UNMEASURED":
        v = ("HOLD", "baseline_unmeasured")
    elif unmeasured:
        v = ("HOLD", "unmeasured_cells")
    elif measured == 0:
        v = ("HOLD", "no_alternatives")
    elif rate >= m["emin"]:
        v = ("ESCALATE", "fragile")
    elif sweep_flips == 0 and rate > m["hmax"]:
        v = ("ESCALATE", "interaction_only")
    elif rate <= m["hmax"]:
        v = ("HEALTHY", "robust")
    else:
        v = ("HOLD", "between_bands")
    if full:
        interaction = "true" if (flips > 0 and sweep_flips == 0) else "false"
    else:
        interaction = "n/a"
    return {"verdict": v, "rate": rate, "fragile": fragile, "ties": ties, "rates": rates,
            "sweep_flips": sweep_flips, "interaction": interaction, "full": full}


def report(m):
    res = analyse(m)
    g = gate(m, res)
    v, why = g["verdict"]
    measured, flips = res["measured"], res["flips"]
    sweep_alts = sum(t for _, t in res["sweep"].values())
    rev_ok = res["base"] in ("A", "B") and res["unmeasured"] == 0
    out = [
        f"{v} {why}",
        f"baseline={res['base']} cells={res['cells']} measured={measured} unmeasured={res['unmeasured']}",
        f"grid_flips={'n/a' if flips is None else f'{flips}/{measured}'} flip_rate={'n/a' if g['rate'] is None else g['rate']}",
        "reversals=" + (f"{res['revs']}/{measured}" if rev_ok else "n/a"),
        "sweep_flips=" + ("n/a" if g["sweep_flips"] is None else f"{g['sweep_flips']}/{sweep_alts}"),
        f"interaction={g['interaction']}",
        f"most_fragile={g['fragile']}",
        f"most_fragile_ties={g['ties']}",
    ]
    for d in DIMS:
        f, t = res["sweep"][d]
        pf, pt, ps = res["pair"][d]
        pr = g["rates"][d]
        out.append(f"dim {d} sweep={'n/a' if f is None else f'{f}/{t}'} pairs={pf}/{pt} skipped={ps} pair_rate={'n/a' if pr is None else pr}")
    return v, out


def main(argv):
    try:
        doc = load(argv)
        m = validate(doc)
        v, out = report(m)
    except Deny as d:
        sys.stderr.write(f"DENY {d.code}: {DETAIL[d.code]}\n")
        return 2
    sys.stdout.write("\n".join(out) + "\n")
    return 0 if v == "HEALTHY" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
