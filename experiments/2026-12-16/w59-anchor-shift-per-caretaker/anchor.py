"""W59 build (stdlib only, exact Fractions): per-caretaker anchoring on a visible prior answer.
Each record is one item for one caretaker: blind (answer with no prior shown), control (a second answer, prior still hidden),
shown (the prior answer made visible), seen (answer with the prior visible). On items where shown != blind:
shifted = seen == shown, control_hits = control == shown; excess = (shifted - control_hits) / opportunities.
Each caretaker is reported separately in fixed label order; nothing is combined into one group answer or score.
Run: python3 -B anchor.py FILE"""
import errno, json, os, re, stat, sys
from fractions import Fraction as F

MAX_BYTES = 65536; MAX_DEPTH = 3; MAX_GRID = 255; BIT_BUDGET = 8   # excess = (s - r)/d with |s - r| <= d <= 128 -> <= 8 bits
CAPS = {"items": (1, 128), "caretakers": (1, 3), "options": (2, 9)}   # records are unique (item, caretaker) pairs, so bounded by the grid cap
TOP = ["schema", "params", "records"]
REC = ["round", "item", "caretaker", "blind", "control", "shown", "seen"]
PAR = ["caretakers", "options", "anchor_threshold", "min_opportunities", "as_of_round", "expiry_round", "on_unmeasured", "on_expiry"]
ID_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}", re.ASCII); CT_RE = re.compile(r"C[1-9]", re.ASCII)
RAT_RE = re.compile(r"(0|[1-9][0-9]{0,2})/[1-9][0-9]{0,2}", re.ASCII); INT_RE = re.compile(r"(0|[1-9][0-9]{0,3})", re.ASCII)

class Deny(Exception):
    def __init__(self, code, detail=""): super().__init__(code); self.code = code; self.detail = detail
class FloatTok:
    """Marker for any JSON float token; a float is rejected later as bad_type."""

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
    if len(argv) != 1: raise Deny("bad_argv", "usage: anchor.py FILE")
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
    ok = {"int": type(x) is int, "str": type(x) is str, "list": type(x) is list, "obj": type(x) is dict}[kind]
    if not ok: raise Deny("bad_type", where)
def _keys(o, keys, where):
    for k in o:
        if k not in keys: raise Deny("unknown_key", f"{where}.{k}")
    for k in keys:
        if k not in o: raise Deny("missing_field", f"{where}.{k}")

def validate(doc):
    _typ(doc, "obj", "$")
    if doc.get("schema") != "w59-anchor/1": raise Deny("bad_schema")
    _keys(doc, TOP, "$"); p = doc["params"]; _typ(p, "obj", "params"); _keys(p, PAR, "params")
    _typ(doc["records"], "list", "records")
    for i, r in enumerate(doc["records"]):
        _typ(r, "obj", f"records[{i}]"); _keys(r, REC, f"records[{i}]")
        for k in ("round", "blind", "control", "shown", "seen"): _typ(r[k], "int", f"records[{i}].{k}")
        for k in ("item", "caretaker"): _typ(r[k], "str", f"records[{i}].{k}")
    _typ(p["caretakers"], "list", "params.caretakers")
    for c in p["caretakers"]: _typ(c, "str", "params.caretakers[]")
    for k in ("options", "min_opportunities", "as_of_round", "expiry_round"): _typ(p[k], "int", f"params.{k}")
    for k in ("anchor_threshold", "on_unmeasured", "on_expiry"): _typ(p[k], "str", f"params.{k}")
    recs = doc["records"]
    for i, r in enumerate(recs):
        if not ID_RE.fullmatch(r["item"]): raise Deny("bad_id", f"records[{i}].item")
        if not CT_RE.fullmatch(r["caretaker"]): raise Deny("bad_id", f"records[{i}].caretaker")
    for c in p["caretakers"]:
        if not CT_RE.fullmatch(c): raise Deny("bad_id", "params.caretakers")
    if not RAT_RE.fullmatch(p["anchor_threshold"]): raise Deny("bad_rational", "params.anchor_threshold")
    thr = F(p["anchor_threshold"])
    if not recs: raise Deny("empty_input", "records")
    items = sorted(set(r["item"] for r in recs)); reg = p["caretakers"]
    for name, n in (("items", len(items)), ("caretakers", len(reg)), ("options", p["options"])):
        lo, hi = CAPS[name]
        if not lo <= n <= hi: raise Deny("count_cap", name)
    if len(items) * len(reg) > MAX_GRID: raise Deny("grid_too_large", f"{len(items)}x{len(reg)}>{MAX_GRID}")
    if len(set(reg)) != len(reg): raise Deny("duplicate_id", "params.caretakers")
    for r in recs:
        if r["caretaker"] not in reg: raise Deny("unknown_caretaker", r["item"])
    if p["on_unmeasured"] != "HOLD": raise Deny("bad_on_unmeasured")
    if p["on_expiry"] not in ("HOLD", "ESCALATE"): raise Deny("bad_on_expiry")
    pairs = set()
    for r in recs:
        if (r["item"], r["caretaker"]) in pairs: raise Deny("duplicate_record", f"{r['item']}/{r['caretaker']}")
        pairs.add((r["item"], r["caretaker"]))
        if any(not 0 <= r[k] < p["options"] for k in ("blind", "control", "shown", "seen")) or r["round"] < 0: raise Deny("domain_error", r["item"])
    if not 0 <= thr <= 1 or not 1 <= p["min_opportunities"] <= 128 or p["as_of_round"] < 0 or not 0 <= p["expiry_round"] <= 9999: raise Deny("domain_error", "params range")
    return {"recs": recs, "reg": sorted(reg), "thr": thr, "minop": p["min_opportunities"], "as_of": p["as_of_round"],
            "expiry": p["expiry_round"], "on_expiry": p["on_expiry"], "last": max(r["round"] for r in recs)}

STATS = {"max_bits": 0}
def chk(x):
    b = max(abs(x.numerator).bit_length(), x.denominator.bit_length()); STATS["max_bits"] = max(STATS["max_bits"], b)
    if b > BIT_BUDGET: raise Deny("bit_budget_exceeded", str(b))
    return x
def per_caretaker(m):
    rows = {}
    for c in m["reg"]:
        rs = [r for r in m["recs"] if r["caretaker"] == c and r["shown"] != r["blind"]]
        d = len(rs); s = sum(r["seen"] == r["shown"] for r in rs); h = sum(r["control"] == r["shown"] for r in rs)
        rows[c] = {"d": d, "s": s, "h": h, "excess": chk(F(s - h, d)) if d else None}
    return rows
def verdict(m, rows):
    if m["as_of"] <= m["last"]:
        return (m["on_expiry"], "expired") if m["as_of"] > m["expiry"] else ("HOLD", "window_open")
    if any(rows[c]["d"] < m["minop"] for c in m["reg"]): return ("HOLD", "unmeasured")
    if any(rows[c]["excess"] > m["thr"] for c in m["reg"]): return ("ESCALATE", "anchoring_review")
    return ("HEALTHY", "within_threshold")
def run(m):
    rows = per_caretaker(m); v = verdict(m, rows)
    out = [f"{v[0]} {v[1]}", f"threshold={m['thr']} min_opportunities={m['minop']} as_of_round={m['as_of']}"]
    for c in m["reg"]:                       # fixed label order; each caretaker separately, never ranked or combined
        r = rows[c]
        st = "unmeasured" if r["d"] < m["minop"] else ("above" if r["excess"] > m["thr"] else "within")
        out.append(f"caretaker {c} opportunities={r['d']} shifted={r['s']} control_hits={r['h']} excess={'n/a' if r['excess'] is None else r['excess']} status={st}")
    return v[0], out
def main(argv):
    try: m = validate(load(argv)); v, out = run(m)
    except Deny as d:
        sys.stderr.write(f"DENY {d.code}: {d.detail}\n"); return 2
    sys.stdout.write("\n".join(out) + "\n"); return 0 if v == "HEALTHY" else 1
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
