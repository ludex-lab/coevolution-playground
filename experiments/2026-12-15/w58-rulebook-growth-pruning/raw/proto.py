"""W58 clean-room prototype (stdlib only; exact Fractions). Weekly rulebook growth and pruning report over a
synthetic event log. Run: python3 -B proto.py FILE"""
import errno, json, os, re, stat, sys
from fractions import Fraction as F

MAX_BYTES = 65536; MAX_DEPTH = 3; BIT_BUDGET = 7; MAX_GRID = 1024
CAPS = {"events": (1, 512), "weeks": (1, 52), "rules": (1, 64), "caretakers": (1, 3)}
KINDS = ["add", "amend", "retire", "cite"]
TOP = ["schema", "events", "params"]
EV_KEYS = ["week", "kind", "rule", "caretaker"]
PARAM_KEYS = ["caretakers", "as_of_week", "expiry_week", "dead_weeks", "dead_threshold", "monotone_k", "sunset", "on_unmeasured", "on_expiry"]
ID_RE = re.compile(r"[a-z][a-z0-9_-]{0,31}", re.ASCII); CT_RE = re.compile(r"C[1-9]", re.ASCII)
RAT_RE = re.compile(r"(0|[1-9][0-9]{0,2})(/[1-9][0-9]{0,2})?", re.ASCII); INT_RE = re.compile(r"(0|[1-9][0-9]{0,3})", re.ASCII)

class Deny(Exception):
    def __init__(self, code, detail=""): super().__init__(code); self.code = code; self.detail = detail
class FloatTok:
    """marker for a JSON float (rejected later as bad_type)"""

def depth_scan(text):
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
def _const(name): raise Deny("non_finite", name)
def _int(s):
    if not INT_RE.fullmatch(s): raise Deny("bad_number", s[:16])
    return int(s)

def read_capped(path):
    try: fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except OSError as e:
        if e.errno == errno.ELOOP: raise Deny("not_regular_file", "symlink")
        raise Deny("io_error", errno.errorcode.get(e.errno, "OSError"))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode): raise Deny("not_regular_file", "mode")
        chunks = []; n = 0
        while n <= MAX_BYTES:
            b = os.read(fd, MAX_BYTES + 1 - n)
            if not b: break
            chunks.append(b); n += len(b)
        return b"".join(chunks)
    except OSError as e: raise Deny("io_error", errno.errorcode.get(e.errno, "OSError"))
    finally: os.close(fd)

def load(argv):
    if len(argv) != 1: raise Deny("bad_argv", "usage: proto.py FILE")
    data = read_capped(argv[0])
    if len(data) > MAX_BYTES: raise Deny("input_too_large", ">65536 bytes")
    if data.startswith(b"\xef\xbb\xbf"): raise Deny("bom_rejected")
    try: text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError: raise Deny("bad_utf8")
    if depth_scan(text) > MAX_DEPTH: raise Deny("too_deep")
    try: return json.loads(text, object_pairs_hook=_pairs, parse_constant=_const, parse_int=_int, parse_float=lambda s: FloatTok())
    except Deny: raise
    except (ValueError, RecursionError): raise Deny("bad_json")

def _typ(x, kind, where):
    if isinstance(x, FloatTok): raise Deny("bad_type", where + " float")
    if not {"int": type(x) is int, "str": type(x) is str, "list": type(x) is list, "obj": type(x) is dict}[kind]: raise Deny("bad_type", where)
def _keys(o, keys, where):
    for k in o:
        if k not in keys: raise Deny("unknown_key", f"{where}.{k}")
    for k in keys:
        if k not in o: raise Deny("missing_field", f"{where}.{k}")

def validate(doc):
    _typ(doc, "obj", "$")
    if doc.get("schema") != "w58-rulebook/1": raise Deny("bad_schema")
    _keys(doc, TOP, "$")
    _typ(doc["events"], "list", "events")
    for i, e in enumerate(doc["events"]):
        _typ(e, "obj", f"events[{i}]"); _keys(e, EV_KEYS, f"events[{i}]")
        _typ(e["week"], "int", f"events[{i}].week")
        for kk in ("kind", "rule", "caretaker"): _typ(e[kk], "str", f"events[{i}].{kk}")
    p = doc["params"]; _typ(p, "obj", "params"); _keys(p, PARAM_KEYS, "params")
    _typ(p["caretakers"], "list", "params.caretakers")
    for i, c in enumerate(p["caretakers"]): _typ(c, "str", f"params.caretakers[{i}]")
    for kk in ("as_of_week", "expiry_week", "dead_weeks", "monotone_k"): _typ(p[kk], "int", f"params.{kk}")
    _typ(p["dead_threshold"], "str", "params.dead_threshold")
    for kk in ("sunset", "on_unmeasured", "on_expiry"): _typ(p[kk], "str", f"params.{kk}")
    # syntax
    evs = []
    for i, e in enumerate(doc["events"]):
        if not ID_RE.fullmatch(e["rule"]): raise Deny("bad_id", f"events[{i}].rule")
        if not CT_RE.fullmatch(e["caretaker"]): raise Deny("bad_id", f"events[{i}].caretaker")
        evs.append(dict(e))
    reg = list(p["caretakers"])
    for i, c in enumerate(reg):
        if not CT_RE.fullmatch(c): raise Deny("bad_id", f"params.caretakers[{i}]")
    if not RAT_RE.fullmatch(p["dead_threshold"]): raise Deny("bad_rational", "params.dead_threshold")
    thr = F(p["dead_threshold"])
    # counts / caps / grid
    if not evs: raise Deny("empty_input", "events")
    rules = sorted(set(e["rule"] for e in evs))
    logged = max(e["week"] for e in evs) + 1
    weeks = max(logged, p["as_of_week"]) if p["as_of_week"] >= 0 else logged   # series spans 0..as_of_week-1
    for name, n in (("events", len(evs)), ("weeks", weeks), ("rules", len(rules)), ("caretakers", len(reg))):
        lo, hi = CAPS[name]
        if not lo <= n <= hi: raise Deny("count_cap", name)
    if weeks * len(rules) > MAX_GRID: raise Deny("grid_too_large", f"{weeks}x{len(rules)}>{MAX_GRID}")
    # identity / registry / enums / policy
    if len(set(reg)) != len(reg): raise Deny("duplicate_id", "params.caretakers")
    for e in evs:
        if e["caretaker"] not in reg: raise Deny("unknown_caretaker", e["rule"])
    for e in evs:
        if e["kind"] not in KINDS: raise Deny("bad_enum", f"events.{e['kind']}")
    for kk in ("sunset", "on_unmeasured", "on_expiry"):
        if kk == "sunset":
            if p[kk] not in ("on", "off"): raise Deny("bad_enum", "params.sunset")
        elif p[kk] not in ("HOLD", "ESCALATE") and not (kk == "on_unmeasured" and p[kk] == "HOLD"):
            raise Deny("bad_on_unmeasured" if kk == "on_unmeasured" else "bad_on_expiry")
    # domain
    if any(evs[i]["week"] > evs[i+1]["week"] for i in range(len(evs) - 1)): raise Deny("week_order", "events not in week order")
    if p["as_of_week"] < 1: raise Deny("domain_error", "as_of_week < 1")
    if not 1 <= p["dead_weeks"] <= 52 or not 1 <= p["monotone_k"] <= 52 or not 0 <= thr <= 1: raise Deny("domain_error", "params range")
    live = set(); seen = set()
    for e in evs:
        r, k = e["rule"], e["kind"]
        if k == "add":
            if r in live: raise Deny("domain_error", f"{r} add while active")
            if r in seen: raise Deny("id_reused", f"{r} re-added after retire")
            live.add(r); seen.add(r)
        elif r not in live: raise Deny("domain_error", f"{r} {k} while not active")
        elif k == "retire": live.discard(r)
    return {"evs": evs, "reg": sorted(reg), "weeks": weeks, "rules": rules, "as_of": p["as_of_week"], "logged": logged, "expiry": p["expiry_week"],
            "N": p["dead_weeks"], "thr": thr, "K": p["monotone_k"], "sunset": p["sunset"] == "on", "on_expiry": p["on_expiry"]}

STATS = {"max_bits": 0}
def chk(x):
    x = F(x); b = max(x.numerator.bit_length(), x.denominator.bit_length())
    STATS["max_bits"] = max(STATS["max_bits"], b)
    if b > BIT_BUDGET: raise Deny("bit_budget_exceeded", str(b))
    return x

def weekly(m, sunset):
    """Replay events week by week. Sunset: at week end, an active rule with last cite (or its add week) <= w - N is retired."""
    active = {}; rows = []; by_week = {}
    for e in m["evs"]: by_week.setdefault(e["week"], []).append(e)
    live_rets = []
    for w in range(m["as_of"]):   # full range 0..as_of_week-1; quiet weeks still age rules
        adds = rets = 0
        for e in by_week.get(w, []):
            r = e["rule"]
            if e["kind"] == "add": active[r] = {"add": w, "cite": None, "by": e["caretaker"]}; adds += 1
            elif e["kind"] == "cite": active[r]["cite"] = w
            elif e["kind"] == "retire":
                c = active[r]["cite"]
                if c is not None and c > w - m["N"]: live_rets.append((w, r))
                del active[r]; rets += 1
        sun = 0
        if sunset:
            for r in sorted(active):
                last = active[r]["cite"] if active[r]["cite"] is not None else active[r]["add"]
                if last <= w - m["N"]: del active[r]; sun += 1
        dead = [r for r in active if (active[r]["cite"] if active[r]["cite"] is not None else active[r]["add"]) <= w - m["N"]]
        n = len(active)
        rows.append({"week": w, "adds": adds, "retires": rets, "sunset_retires": sun, "net": adds - rets - sun, "active": n,
                     "dead": len(dead), "dead_share": chk(F(len(dead), n)) if n else None,
                     "active_by": {c: sum(1 for r in active if active[r]["by"] == c) for c in m["reg"]}})
    m["live_rets"] = live_rets
    return rows

def verdict(m, rows):
    """Closed when as_of_week > last logged week. Otherwise HOLD window_open, or the on_expiry value if as_of_week > expiry_week."""
    if m["as_of"] <= m["logged"] - 1:
        return (m["on_expiry"], "expired") if m["as_of"] > m["expiry"] else ("HOLD", "window_open")
    if not rows: return ("HOLD", "unmeasured")
    last = rows[-1]
    if last["active"] == 0: return ("HOLD", "unmeasured")
    if m["live_rets"]: return ("ESCALATE", "retire_review")
    k = rows[-m["K"]:]
    if len(k) == m["K"] and all(r["net"] > 0 for r in k) and all(r["retires"] + r["sunset_retires"] == 0 for r in k): return ("ESCALATE", "pruning_review")
    if last["dead_share"] > m["thr"]: return ("ESCALATE", "pruning_review")
    return ("HEALTHY", "within_threshold")

def run(m):
    rows = weekly(m, m["sunset"]); v = verdict(m, rows)
    out = [f"{v[0]} {v[1]}", f"sunset={'on' if m['sunset'] else 'off'} weeks={len(rows)} as_of_week={m['as_of']} dead_weeks={m['N']} threshold={m['thr']} monotone_k={m['K']}"]
    for r in rows:
        out.append(f"week {r['week']} adds={r['adds']} retires={r['retires']} sunset_retires={r['sunset_retires']} net={r['net']} active={r['active']} dead={r['dead']} dead_share={'n/a' if r['dead_share'] is None else r['dead_share']}")
    for c in m["reg"]:                                     # fixed label order; counts only, never ranked or combined
        out.append(f"caretaker {c} adds={sum(1 for e in m['evs'] if e['caretaker'] == c and e['kind'] == 'add')} retires={sum(1 for e in m['evs'] if e['caretaker'] == c and e['kind'] == 'retire')} active_added={rows[-1]['active_by'][c]}")
    return v[0], out

def main(argv):
    try:
        m = validate(load(argv)); v, out = run(m)
    except Deny as d:
        sys.stderr.write(f"DENY {d.code}: {d.detail}\n"); return 2
    sys.stdout.write("\n".join(out) + "\n")
    return 0 if v == "HEALTHY" else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
