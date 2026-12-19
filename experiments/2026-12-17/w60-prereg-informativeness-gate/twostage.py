"""W60 build two-stage informativeness mode (from the v5 prototype twostage_v5.py) (stdlib only, exact Fractions). Clean-room. Replaces the v1 B12 idea.
Design: a pilot of m trials estimates the unit rate (c of m); the predicted held rate is g(c/m), where g(p) is the
probability that one unit of the final rule holds ("unit HELD iff lo <= Y <= hi, Y ~ Binomial(units, p)"). The main run
has R replications; HELD iff |X/R - g(c/m)| <= tol, X ~ Binomial(R, g(q)). So
  P(HELD) = sum_c Bin(m, c | p) * P(|X/R - g(c/m)| <= tol),  X ~ Bin(R, g(q)),
computed exactly. Each scenario gives a pilot unit rate p and a main unit rate q.
FIX-R2-1 structure, checked for every hypothesis (DENY scenario_mismatch otherwise):
  working.pilot = working.main; half.pilot = working.pilot; chance.main = working.main;
  half.main = working.main + HALF_DELTA (HALF_DELTA fixed in source); chance.pilot = CHANCE_PILOT (fixed in source).
A null half stays unmeasured (HOLD); the half clauses are skipped but the working and chance clauses are still checked (FIX-R3-1).
A null working or a null chance is DENY scenario_mismatch (FIX-R3-5).
FIX-R3-4 interval input: a rate may be written "[lo,hi]" (each end up to 26 digits, lo <= hi). Every B22 clause is applied at
both ends: working.pilot.e = working.main.e, half.pilot.e = working.pilot.e, chance.main.e = working.main.e,
half.main.e = working.main.e + HALF_DELTA, chance.pilot.e = CHANCE_PILOT, for e = lo and e = hi. A point rate is [x,x].
The whole design is then evaluated at the low ends and at the high ends; if the two verdicts (verdict and reason) differ,
the result is ESCALATE rounding_unstable (B18). Point-only inputs give exactly the v3 output. Each hypothesis has its own row in file order; the rule row
("every hypothesis HELD", product, independence assumed) comes last. FIX-R4-1(a): Top takes point rates only. Any rate string that starts with "[" (interval syntax, well-formed or not)
is DENY interval_unsupported, checked where rates are parsed (priority of bad_rational). The v4 interval code below is
unreachable for accepted inputs and is kept only so the mutant that removes the check restores the v4 behaviour.
Run: python3 -I -B twostage_v5.py FILE"""
import errno, json, os, re, stat, sys
from fractions import Fraction as F
from math import comb

MAX_BYTES = 65536; MAX_DEPTH = 4; MAX_GRID = 1023; RATE_DIGITS = 26   # depth 4: root > hypotheses > hypothesis > scenario
CAPS = {"hypotheses": (1, 4), "units": (1, 16), "pilot": (1, 512), "reps": (1, 256)}
D_MAX = 10 ** RATE_DIGITS - 1
MAX_EXP = max(n * min(CAPS["pilot"][1], MAX_GRID // n) + n * CAPS["units"][1] * CAPS["reps"][1] for n in range(1, CAPS["hypotheses"][1] + 1))
BIT_BUDGET = (D_MAX ** MAX_EXP).bit_length()   # unreduced rule den <= D^E, E = n*m + n*units*R with n*m <= 1023, m <= 512; max over n=1..4 is n=4, m=255: E = 17404
# FIX-3: lab bounds and used seeds are pinned here, not taken from the input
LAB_BOUNDS = {"certain_ceiling": F(19, 20), "power_floor": F(1, 2), "chance_ceiling": F(1, 20), "separation_floor": F(1, 5)}
LAB_USED_SEEDS = frozenset([20261217, 51720361, 8112026] + list(range(1, 201)) + [762603805, 567537668])
# FIX-R2-1: scenario constants pinned in source
HALF_DELTA = F(1, 20)
CHANCE_PILOT = F(1, 4)
TOP = ["schema", "params", "hypotheses"]
HYP = ["id", "units", "lo", "hi", "working", "half", "chance"]
SCN = ["pilot", "main"]
PAR = ["pilot_size", "reps", "tol", "seed", "used_seeds", "as_of_step", "expiry_step", "on_unmeasured", "on_expiry"]
ID_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,15}", re.ASCII)
RAT_RE = re.compile(r"(0|[1-9][0-9]{0,25})(/[1-9][0-9]{0,25})?", re.ASCII)
INT_RE = re.compile(r"0|[1-9][0-9]{0,8}", re.ASCII)
RATP = r"(?:0|[1-9][0-9]{0,25})(?:/[1-9][0-9]{0,25})?"
IV_RE = re.compile(r"\[(" + RATP + "),(" + RATP + r")\]", re.ASCII)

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
    if len(argv) != 1: raise Deny("bad_argv", "usage: twostage.py FILE")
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
          "scn_or_null": type(x) is dict or x is None}[kind]
    if not ok: raise Deny("bad_type", where)
def _keys(o, keys, where):
    for k in o:
        if k not in keys: raise Deny("unknown_key", f"{where}.{k}")
    for k in keys:
        if k not in o: raise Deny("missing_field", f"{where}.{k}")
def _rat(s, where):
    if not RAT_RE.fullmatch(s): raise Deny("bad_rational", where)
    return F(s)
def _rate(s, where):
    """Point "a" or "a/b" -> (x, x, False); interval "[lo,hi]" -> (lo, hi, True)."""
    if s.startswith("["): raise Deny("interval_unsupported", where)
    if RAT_RE.fullmatch(s): x = F(s); return (x, x, False)
    m = IV_RE.fullmatch(s)
    if not m: raise Deny("bad_rational", where)
    return (F(m.group(1)), F(m.group(2)), True)

def validate(doc):
    _typ(doc, "obj", "$")
    if doc.get("schema") != "w60-twostage/1": raise Deny("bad_schema")
    _keys(doc, TOP, "$"); p = doc["params"]; _typ(p, "obj", "params"); _keys(p, PAR, "params")
    hs = doc["hypotheses"]; _typ(hs, "list", "hypotheses")
    for i, h in enumerate(hs):
        w = f"hypotheses[{i}]"
        _typ(h, "obj", w); _keys(h, HYP, w)
        for k in ("units", "lo", "hi"): _typ(h[k], "int", f"{w}.{k}")
        _typ(h["id"], "str", f"{w}.id")
        for k in ("working", "half", "chance"):
            _typ(h[k], "scn_or_null", f"{w}.{k}")
            if h[k] is not None:
                _keys(h[k], SCN, f"{w}.{k}")
                for s in SCN: _typ(h[k][s], "str", f"{w}.{k}.{s}")
    for k in ("pilot_size", "reps", "seed", "as_of_step", "expiry_step"): _typ(p[k], "int", f"params.{k}")
    _typ(p["used_seeds"], "list", "params.used_seeds")
    for s in p["used_seeds"]: _typ(s, "int", "params.used_seeds[]")
    for k in ("tol", "on_unmeasured", "on_expiry"): _typ(p[k], "str", f"params.{k}")
    for i, h in enumerate(hs):
        if not ID_RE.fullmatch(h["id"]): raise Deny("bad_id", f"hypotheses[{i}].id")
    tol = _rat(p["tol"], "params.tol")
    rates = []
    for i, h in enumerate(hs):
        rates.append({k: (None if h[k] is None else {s: _rate(h[k][s], f"hypotheses[{i}].{k}.{s}") for s in SCN}) for k in ("working", "half", "chance")})
    interval = any(v[s][2] for r in rates for v in r.values() if v is not None for s in SCN)
    if not hs: raise Deny("empty_input", "hypotheses")
    if not 1 <= len(hs) <= CAPS["hypotheses"][1]: raise Deny("count_cap", "hypotheses")
    if len(p["used_seeds"]) > 32: raise Deny("count_cap", "used_seeds")
    for h in hs:
        if not CAPS["units"][0] <= h["units"] <= CAPS["units"][1]: raise Deny("count_cap", "units")
    for name in ("pilot", "reps"):
        n = p["pilot_size" if name == "pilot" else "reps"]
        if not CAPS[name][0] <= n <= CAPS[name][1]: raise Deny("count_cap", name)
    grid = len(hs) * p["pilot_size"]
    if grid > MAX_GRID: raise Deny("grid_too_large", f"{grid}>{MAX_GRID}")
    if len(set(h["id"] for h in hs)) != len(hs): raise Deny("duplicate_id", "hypotheses.id")
    if p["on_unmeasured"] != "HOLD": raise Deny("bad_on_unmeasured")
    if p["on_expiry"] not in ("HOLD", "ESCALATE"): raise Deny("bad_on_expiry")
    for h, r in zip(hs, rates):
        if not 0 <= h["lo"] <= h["hi"] <= h["units"]: raise Deny("domain_error", h["id"])
        for v in r.values():
            if v is not None and any(not 0 <= x <= 1 for s in SCN for x in v[s][:2]): raise Deny("domain_error", h["id"])
            if v is not None and any(v[s][0] > v[s][1] for s in SCN): raise Deny("domain_error", h["id"])
    if not 0 <= tol < 1: raise Deny("domain_error", "params.tol")
    for h, r in zip(hs, rates):
        if r["working"] is None or r["chance"] is None: raise Deny("scenario_mismatch", h["id"])
        w = r["working"]; c = r["chance"]; hf = r["half"]
        for e in (0, 1):   # FIX-R3-4: both ends
            bad = w["pilot"][e] != w["main"][e] or c["main"][e] != w["main"][e] or c["pilot"][e] != CHANCE_PILOT
            if hf is not None:
                bad = bad or hf["pilot"][e] != w["pilot"][e] or hf["main"][e] != w["main"][e] + HALF_DELTA
            if bad: raise Deny("scenario_mismatch", h["id"])
    pt = [{k: (None if v is None else {s: (v[s][0], v[s][1]) for s in SCN}) for k, v in r.items()} for r in rates]
    return {"hs": hs, "rates": pt, "interval": interval, "tol": tol, "m": p["pilot_size"], "R": p["reps"], "seed": p["seed"],
            "used": LAB_USED_SEEDS | set(p["used_seeds"]), "as_of": p["as_of_step"], "expiry": p["expiry_step"],
            "on_expiry": p["on_expiry"]}

STATS = {"max_bits": 0}
def chk_bits(b, den_bits):
    """Bit check on the unreduced representation (num <= den, so den bits dominate); the analytic bound counts unreduced bits."""
    STATS["max_bits"] = max(STATS["max_bits"], b); STATS["max_reduced_den_bits"] = max(STATS.get("max_reduced_den_bits", 0), den_bits)
    if b > BIT_BUDGET: raise Deny("bit_budget_exceeded", str(b))
def unit_held(n, lo, hi, p):
    a, b = p.numerator, p.denominator
    return F(sum(comb(n, j) * a ** j * (b - a) ** (n - j) for j in range(lo, hi + 1)), b ** n)
def _ceil(x): return -(-x.numerator // x.denominator)
def _floor(x): return x.numerator // x.denominator
class Raw:
    """Unreduced num/den kept for the bit accounting; red is the reduced Fraction."""
    def __init__(s, num, den): s.num = num; s.den = den; s.red = F(num, den)
def two_stage(h, m, R, tol, p, q):
    """sum_c Bin(m,c|p) * P(|X/R - g(c/m)| <= tol), X ~ Bin(R, g(q)); integer arithmetic, unreduced."""
    P = unit_held(h["units"], h["lo"], h["hi"], q)
    pn, pd = P.numerator, P.denominator
    wR = [comb(R, x) * pn ** x * (pd - pn) ** (R - x) for x in range(R + 1)]
    cum = [0]
    for w in wR: cum.append(cum[-1] + w)
    a, b = p.numerator, p.denominator
    num = 0
    for c in range(m + 1):
        gc = unit_held(h["units"], h["lo"], h["hi"], F(c, m))
        lo = max(_ceil(R * (gc - tol)), 0); hi = min(_floor(R * (gc + tol)), R)
        win = (cum[hi + 1] - cum[lo]) if lo <= hi else 0
        num += comb(m, c) * a ** c * (b - a) ** (m - c) * win
    return Raw(num, pd ** R * b ** m)
def bits_of(r):
    return max(r.num.bit_length(), r.den.bit_length())
def status(row):
    if row["half"] is None: return "unmeasured"
    bd = LAB_BOUNDS; tags = []
    if row["chance"] > bd["chance_ceiling"]: tags.append("near_uninformative")
    if row["working"] > bd["certain_ceiling"]: tags.append("near_certain")
    if row["working"] < bd["power_floor"]: tags.append("underpowered")
    if row["working"] - row["half"] < bd["separation_floor"]: tags.append("no_separation")
    if row["chance"] > row["half"] or row["half"] > row["working"]: tags.append("inverted")
    return "+".join(tags) if tags else "ok"
def rows_for(m, e=0):
    rows = []; raws = []
    for h, r in zip(m["hs"], m["rates"]):
        row = {"id": h["id"]}; raw = {}
        for k in ("working", "half", "chance"):
            raw[k] = None if r[k] is None else two_stage(h, m["m"], m["R"], m["tol"], r[k]["pilot"][e], r[k]["main"][e])
            row[k] = None if raw[k] is None else raw[k].red
        rows.append(row); raws.append(raw)
    rule = {"id": "ALL"}; rraw = {}
    for k in ("working", "half", "chance"):
        if any(x[k] is None for x in raws): rraw[k] = None
        else:
            n_, d_ = 1, 1
            for x in raws: n_ *= x[k].num; d_ *= x[k].den
            rraw[k] = Raw(n_, d_)
        rule[k] = None if rraw[k] is None else rraw[k].red
    for row, raw in list(zip(rows, raws)) + [(rule, rraw)]:
        for k in ("working", "half", "chance"):
            if raw[k] is not None: chk_bits(bits_of(raw[k]), raw[k].red.denominator.bit_length())
    for x in rows + [rule]: x["status"] = status(x)
    return rows, rule
def verdict(m, rows, rule):
    if m["as_of"] > m["expiry"]: return (m["on_expiry"], "expired")
    if m["seed"] in m["used"]: return ("ESCALATE", "seed_not_fresh")
    if any(x["status"] == "unmeasured" for x in rows + [rule]): return ("HOLD", "unmeasured")
    if any(x["status"] != "ok" for x in rows + [rule]): return ("ESCALATE", "refuse_uninformative")
    return ("HEALTHY", "informative")
def show(x):
    if x is None: return "n/a"
    q = (x.numerator * 10 ** 6 * 2 + x.denominator) // (2 * x.denominator)
    dec = f"{q // 10 ** 6}.{q % 10 ** 6:06d}"
    return f"{x.numerator}/{x.denominator}~{dec}" if x.denominator.bit_length() < 80 else f"~{dec}"
def run(m):
    rows, rule = rows_for(m, 0); v = verdict(m, rows, rule)
    ends = None
    if m["interval"]:
        rows_hi, rule_hi = rows_for(m, 1); v_hi = verdict(m, rows_hi, rule_hi)
        ends = (v, v_hi)
        if v != v_hi: v = ("ESCALATE", "rounding_unstable")
    bd = LAB_BOUNDS
    out = [f"{v[0]} {v[1]}",
           f"mode=two_stage pilot_size={m['m']} reps={m['R']} tol={m['tol']}",
           f"scenario half_delta={HALF_DELTA} chance_pilot={CHANCE_PILOT}",
           f"lab_bounds certain_ceiling={bd['certain_ceiling']} power_floor={bd['power_floor']} chance_ceiling={bd['chance_ceiling']} separation_floor={bd['separation_floor']}",
           ] + ([f"interval lo_end={ends[0][0]} {ends[0][1]} hi_end={ends[1][0]} {ends[1][1]}"] if ends else []) + [
           f"seed={m['seed']} fresh={'no' if m['seed'] in m['used'] else 'yes'} as_of_step={m['as_of']} expiry_step={m['expiry']} independence=assumed"]
    for x in rows + [rule]:
        kind = "hyp" if x is not rule else "rule"
        out.append(f"{kind} {x['id']} working={show(x['working'])} half={show(x['half'])} chance={show(x['chance'])} status={x['status']}")
    return v[0], out
def main(argv):
    try: m = validate(load(argv)); v, out = run(m)
    except Deny as d:
        sys.stderr.write(f"DENY {d.code}: {d.detail}\n"); return 2
    sys.stdout.write("\n".join(out) + "\n"); return 0 if v == "HEALTHY" else 1
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
