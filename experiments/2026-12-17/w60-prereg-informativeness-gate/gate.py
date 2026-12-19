"""W60 build one-stage gate (from the v3 prototype gate_v3.py) (stdlib only, exact Fractions): the frozen v1 gate.py with the rational grammar widened to 24 digits per part (B01) and BIT_BUDGET re-derived as ((10^24-1)^512).bit_length() = 40820 (FIX-R2-4), and show() printing the decimal only when the reduced denominator has 80 bits or more (as twostage_v3.py does). No other change. Clean-room; FIX-2 carry-over from #208 / #206.
Before any result exists, it computes for each preregistered hypothesis "HELD iff lo <= X <= hi, X ~ Binomial(units, p)"
the exact probability P(HELD) under three stated unit rates: working, half (half effect) and chance. The decision rule
row is "every hypothesis HELD" with independence assumed (product). Each hypothesis is reported on its own row in file
order; the rule row comes last. A rule that is near-certain or near-uninformative is refused (ESCALATE).
Run: python3 -I -B gate_v3.py FILE"""
import errno, json, os, re, stat, sys
from fractions import Fraction as F
from math import comb

MAX_BYTES = 65536; MAX_DEPTH = 3; MAX_GRID = 512
D_MAX = 10 ** 24 - 1
BIT_BUDGET = (D_MAX ** MAX_GRID).bit_length()   # rule P has denominator that is a factor of prod b_i^units_i <= (10^24-1)^512 and 0 <= P <= 1
CAPS = {"hypotheses": (1, 4), "units": (1, 256), "used_seeds": (0, 32)}
TOP = ["schema", "params", "hypotheses"]
HYP = ["id", "units", "lo", "hi", "working", "half", "chance"]
PAR = ["seed", "used_seeds", "certain_ceiling", "power_floor", "chance_ceiling", "separation_floor",
       "as_of_step", "expiry_step", "on_unmeasured", "on_expiry"]
ID_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,15}", re.ASCII)
RAT_RE = re.compile(r"(0|[1-9][0-9]{0,23})(/[1-9][0-9]{0,23})?", re.ASCII)
# FIX-3: lab bounds and lab used seeds pinned in source
LAB_BOUNDS = {"certain_ceiling": F(19, 20), "power_floor": F(1, 2), "chance_ceiling": F(1, 20), "separation_floor": F(1, 5)}
LAB_USED_SEEDS = frozenset([20261217, 51720361, 8112026] + list(range(1, 201)) + [762603805, 567537668])
INT_RE = re.compile(r"0|[1-9][0-9]{0,8}", re.ASCII)

class Deny(Exception):
    def __init__(self, code, detail=""): super().__init__(code); self.code = code; self.detail = detail
class FloatTok:
    """Marker for a JSON float literal; floats are rejected as bad_type."""

def depth(text):
    d = mx = 0; ins = esc = False
    for ch in text:
        if ins:
            if esc: esc = False
            elif ch == "\\": esc = True
            elif ch == '"': ins = False
        elif ch == '"': ins = True
        elif ch in "[{": d += 1; mx = max(mx, d)
        elif ch in "]}": d -= 1
    return mx
def _pairs(pairs):
    seen = set()
    for k, _ in pairs:
        if k in seen: raise Deny("duplicate_key", k)
        seen.add(k)
    return dict(pairs)
def _const(s): raise Deny("non_finite", s)
def _int(s):
    if not INT_RE.fullmatch(s): raise Deny("bad_number", s[:16])
    return int(s)
def read_capped(path):
    try: fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except OSError as e:
        raise Deny("not_regular_file", "symlink") if e.errno == errno.ELOOP else Deny("io_error", errno.errorcode.get(e.errno, "OSError"))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode): raise Deny("not_regular_file", "mode")
        buf = b""
        while len(buf) <= MAX_BYTES:
            b = os.read(fd, MAX_BYTES + 1 - len(buf))
            if not b: break
            buf += b
        return buf
    finally: os.close(fd)
def load(argv):
    if len(argv) != 1: raise Deny("bad_argv", "usage: gate.py FILE")
    data = read_capped(argv[0])
    if len(data) > MAX_BYTES: raise Deny("input_too_large", ">65536 bytes")
    if data.startswith(b"\xef\xbb\xbf"): raise Deny("bom_rejected")
    try: text = data.decode("utf-8")
    except UnicodeDecodeError: raise Deny("bad_utf8")
    if depth(text) > MAX_DEPTH: raise Deny("too_deep")
    try: return json.loads(text, object_pairs_hook=_pairs, parse_constant=_const, parse_int=_int, parse_float=lambda s: FloatTok())
    except Deny: raise
    except (ValueError, RecursionError): raise Deny("bad_json")
def _typ(x, kind, where):
    ok = {"int": type(x) is int, "str": type(x) is str, "list": type(x) is list, "obj": type(x) is dict,
          "str_or_null": type(x) is str or x is None}[kind]
    if not ok: raise Deny("bad_type", where)
def _keys(o, keys, where):
    for k in o:
        if k not in keys: raise Deny("unknown_key", f"{where}.{k}")
    for k in keys:
        if k not in o: raise Deny("missing_field", f"{where}.{k}")
def _rat(s, where):
    if not RAT_RE.fullmatch(s): raise Deny("bad_rational", where)
    return F(s)

def validate(doc):
    _typ(doc, "obj", "$")
    if doc.get("schema") != "w60-gate/1": raise Deny("bad_schema")
    _keys(doc, TOP, "$"); p = doc["params"]; _typ(p, "obj", "params"); _keys(p, PAR, "params")
    hs = doc["hypotheses"]; _typ(hs, "list", "hypotheses")
    for i, h in enumerate(hs):
        _typ(h, "obj", f"hypotheses[{i}]"); _keys(h, HYP, f"hypotheses[{i}]")
        for k in ("units", "lo", "hi"): _typ(h[k], "int", f"hypotheses[{i}].{k}")
        for k in ("id", "working", "chance"): _typ(h[k], "str", f"hypotheses[{i}].{k}")
        _typ(h["half"], "str_or_null", f"hypotheses[{i}].half")
    for k in ("seed", "as_of_step", "expiry_step"): _typ(p[k], "int", f"params.{k}")
    _typ(p["used_seeds"], "list", "params.used_seeds")
    for s in p["used_seeds"]: _typ(s, "int", "params.used_seeds[]")
    for k in ("certain_ceiling", "power_floor", "chance_ceiling", "separation_floor", "on_unmeasured", "on_expiry"):
        _typ(p[k], "str", f"params.{k}")
    for i, h in enumerate(hs):
        if not ID_RE.fullmatch(h["id"]): raise Deny("bad_id", f"hypotheses[{i}].id")
    bounds = {k: _rat(p[k], f"params.{k}") for k in ("certain_ceiling", "power_floor", "chance_ceiling", "separation_floor")}
    rates = []
    for i, h in enumerate(hs):
        for k in ("working", "half", "chance"):
            if h[k] is not None and h[k].startswith("["): raise Deny("interval_unsupported", f"hypotheses[{i}].{k}")
        rates.append({k: (None if h[k] is None else _rat(h[k], f"hypotheses[{i}].{k}")) for k in ("working", "half", "chance")})
    if not hs: raise Deny("empty_input", "hypotheses")
    for name, n in (("hypotheses", len(hs)), ("used_seeds", len(p["used_seeds"]))):
        lo, hi = CAPS[name]
        if not lo <= n <= hi: raise Deny("count_cap", name)
    for h in hs:
        lo, hi = CAPS["units"]
        if not lo <= h["units"] <= hi: raise Deny("count_cap", "units")
    total = sum(h["units"] for h in hs)
    if total > MAX_GRID: raise Deny("grid_too_large", f"{total}>{MAX_GRID}")
    if len(set(h["id"] for h in hs)) != len(hs): raise Deny("duplicate_id", "hypotheses.id")
    if p["on_unmeasured"] != "HOLD": raise Deny("bad_on_unmeasured")
    if p["on_expiry"] not in ("HOLD", "ESCALATE"): raise Deny("bad_on_expiry")
    for h, r in zip(hs, rates):
        if not 0 <= h["lo"] <= h["hi"] <= h["units"]: raise Deny("domain_error", h["id"])
        if any(v is not None and not 0 <= v <= 1 for v in r.values()): raise Deny("domain_error", h["id"])
    if any(not 0 <= v <= 1 for v in bounds.values()): raise Deny("domain_error", "params bounds")
    # FIX-3: the input may only tighten the lab bounds
    if bounds["certain_ceiling"] > LAB_BOUNDS["certain_ceiling"]: raise Deny("bounds_too_loose", "params.certain_ceiling")
    if bounds["power_floor"] < LAB_BOUNDS["power_floor"]: raise Deny("bounds_too_loose", "params.power_floor")
    if bounds["chance_ceiling"] > LAB_BOUNDS["chance_ceiling"]: raise Deny("bounds_too_loose", "params.chance_ceiling")
    if bounds["separation_floor"] < LAB_BOUNDS["separation_floor"]: raise Deny("bounds_too_loose", "params.separation_floor")
    return {"hs": hs, "rates": rates, "bounds": bounds, "seed": p["seed"], "used": LAB_USED_SEEDS | set(p["used_seeds"]),
            "as_of": p["as_of_step"], "expiry": p["expiry_step"], "on_expiry": p["on_expiry"]}

STATS = {"max_bits": 0}
def chk(x):
    b = max(x.numerator.bit_length(), x.denominator.bit_length()); STATS["max_bits"] = max(STATS["max_bits"], b)
    if b > BIT_BUDGET: raise Deny("bit_budget_exceeded", str(b))
    return x
def p_held(n, lo, hi, p):
    a, b = p.numerator, p.denominator
    return chk(F(sum(comb(n, j) * a ** j * (b - a) ** (n - j) for j in range(lo, hi + 1)), b ** n))
def status(row, bd):
    if row["half"] is None: return "unmeasured"
    tags = []
    if row["chance"] > bd["chance_ceiling"]: tags.append("near_uninformative")
    if row["working"] > bd["certain_ceiling"]: tags.append("near_certain")
    if row["working"] < bd["power_floor"]: tags.append("underpowered")
    if row["working"] - row["half"] < bd["separation_floor"]: tags.append("no_separation")
    if row["chance"] > row["half"] or row["half"] > row["working"]: tags.append("inverted")
    return "+".join(tags) if tags else "ok"
def rows_for(m):
    rows = []
    for h, r in zip(m["hs"], m["rates"]):
        rows.append({"id": h["id"], "rule": f"{h['lo']}..{h['hi']}/{h['units']}",
                     **{k: (None if r[k] is None else p_held(h["units"], h["lo"], h["hi"], r[k])) for k in ("working", "half", "chance")}})
    rule = {"id": "ALL", "rule": "every hypothesis HELD"}
    for k in ("working", "half", "chance"):
        if any(x[k] is None for x in rows): rule[k] = None
        else:
            v = F(1)
            for x in rows: v *= x[k]
            rule[k] = chk(v)
    for x in rows + [rule]: x["status"] = status(x, m["bounds"])
    return rows, rule
def verdict(m, rows, rule):
    if m["as_of"] > m["expiry"]: return (m["on_expiry"], "expired")
    if m["seed"] in m["used"]: return ("ESCALATE", "seed_not_fresh")
    if any(x["status"] == "unmeasured" for x in rows + [rule]): return ("HOLD", "unmeasured")
    if any(x["status"] != "ok" for x in rows + [rule]): return ("ESCALATE", "refuse_uninformative")
    return ("HEALTHY", "informative")
def show(x):
    if x is None: return "n/a"
    q = (x.numerator * 10 ** 6 * 2 + x.denominator) // (2 * x.denominator)   # round half up, exact integers
    dec = f"{q // 10 ** 6}.{q % 10 ** 6:06d}"
    return f"{x.numerator}/{x.denominator}~{dec}" if x.denominator.bit_length() < 80 else f"~{dec}"   # 24-digit inputs give large results; never convert huge ints to str
def run(m):
    rows, rule = rows_for(m); v = verdict(m, rows, rule); bd = m["bounds"]
    out = [f"{v[0]} {v[1]}",
           f"bounds certain_ceiling={bd['certain_ceiling']} power_floor={bd['power_floor']} chance_ceiling={bd['chance_ceiling']} separation_floor={bd['separation_floor']}",
           f"seed={m['seed']} fresh={'no' if m['seed'] in m['used'] else 'yes'} as_of_step={m['as_of']} expiry_step={m['expiry']} independence=assumed"]
    for x in rows + [rule]:   # file order, then the rule row; no ranking
        kind = "hyp" if x is not rule else "rule"
        out.append(f"{kind} {x['id']} held_if={x['rule'].replace(' ', '_')} working={show(x['working'])} half={show(x['half'])} chance={show(x['chance'])} status={x['status']}")
    return v[0], out
def main(argv):
    try: m = validate(load(argv)); v, out = run(m)
    except Deny as d:
        sys.stderr.write(f"DENY {d.code}: {d.detail}\n"); return 2
    sys.stdout.write("\n".join(out) + "\n"); return 0 if v == "HEALTHY" else 1
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
