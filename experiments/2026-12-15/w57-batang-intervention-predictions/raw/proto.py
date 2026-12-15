"""W57 clean-room prototype (stdlib only; exact Fractions). Pre-registered caretaker predictions on an
append-only sha256 record chain; judge each prediction HELD / FAILED / UNDECIDABLE against synthetic observations.
Run: python3 -B proto.py FILE"""
import errno, hashlib, json, os, re, stat, sys
from fractions import Fraction as F

MAX_BYTES = 65536; MAX_DEPTH = 3; BIT_BUDGET = 32; MAX_GRID = 256   # BIT_BUDGET = analytic bound 32 bits
CAPS = {"records": (1, 64), "observations": (0, 256), "metrics": (1, 8), "caretakers": (1, 3)}
GENESIS = "0" * 64
TOP = ["schema", "metrics", "records", "observations", "params"]
PARAM_KEYS = ["caretakers", "now", "expiry_tick", "small_max", "failed_band", "on_unmeasured", "on_expiry"]
PRED_KEYS = ["kind", "id", "caretaker", "tick", "intervention", "metric", "direction", "size", "tol", "start", "end", "falsifier", "prev_sha256"]
INTV_KEYS = ["kind", "id", "caretaker", "tick", "prev_sha256"]
OBS_KEYS = ["metric", "tick", "value"]
DIRS = ["up", "down", "flat"]; FALS = ["outside_band", "wrong_sign"]
ID_RE = re.compile(r"[a-z][a-z0-9_-]{0,31}", re.ASCII); CT_RE = re.compile(r"C[1-9]", re.ASCII); ARG_INT_RE = re.compile(r"(0|[1-9][0-9]{0,3})", re.ASCII)
RAT_RE = re.compile(r"-?(0|[1-9][0-9]{0,2})(/[1-9][0-9]{0,2})?", re.ASCII)
INT_RE = re.compile(r"(0|[1-9][0-9]{0,3})", re.ASCII); HEX_RE = re.compile(r"[0-9a-f]{64}", re.ASCII)

class Deny(Exception):
    def __init__(self, code, detail=""): super().__init__(code); self.code = code; self.detail = detail
class FloatTok:
    """marker for a JSON float (rejected later as bad_type)"""

def depth_scan(text):                      # O(n), escape-aware, ignores brackets inside strings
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

def parse_args(argv):
    """proto.py FILE [--expect-count N] [--expect-tip HEX]  (each option at most once, any order after FILE)"""
    usage = "usage: proto.py FILE [--expect-count N] [--expect-tip SHA256]"
    if not argv or len(argv) > 5: raise Deny("bad_argv", usage)
    path = argv[0]; exp = {"count": None, "tip": None}; rest = argv[1:]
    while rest:
        opt = rest.pop(0)
        if opt not in ("--expect-count", "--expect-tip") or not rest: raise Deny("bad_argv", usage)
        val = rest.pop(0); key = "count" if opt == "--expect-count" else "tip"
        if exp[key] is not None: raise Deny("bad_argv", "repeated " + opt)
        if key == "count":
            if not ARG_INT_RE.fullmatch(val): raise Deny("bad_argv", "--expect-count")
            exp[key] = int(val)
        else:
            if not HEX_RE.fullmatch(val): raise Deny("bad_argv", "--expect-tip")
            exp[key] = val
    return path, exp

def load(argv):
    path, exp = parse_args(argv)
    data = read_capped(path)
    if len(data) > MAX_BYTES: raise Deny("input_too_large", ">65536 bytes")
    if data.startswith(b"\xef\xbb\xbf"): raise Deny("bom_rejected")
    try: text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError: raise Deny("bad_utf8")
    if depth_scan(text) > MAX_DEPTH: raise Deny("too_deep")
    return text, exp

def parse_json(text):
    try: return json.loads(text, object_pairs_hook=_pairs, parse_constant=_const, parse_int=_int, parse_float=lambda s: FloatTok())
    except Deny: raise
    except (ValueError, RecursionError): raise Deny("bad_json")

def load_doc(argv):
    text, exp = load(argv)
    return parse_json(text), exp

def _typ(x, kind, where):
    if isinstance(x, FloatTok): raise Deny("bad_type", where + " float")
    if not {"int": type(x) is int, "str": type(x) is str, "list": type(x) is list, "obj": type(x) is dict}[kind]: raise Deny("bad_type", where)
def _keys(o, keys, where):
    for k in o:
        if k not in keys: raise Deny("unknown_key", f"{where}.{k}")
    for k in keys:
        if k not in o: raise Deny("missing_field", f"{where}.{k}")
def _rat(s, where):
    if not RAT_RE.fullmatch(s): raise Deny("bad_rational", where)
    return F(s)
def _re(rx, s, where):
    if not rx.fullmatch(s): raise Deny("bad_id", where)
    return s

def canon(rec):                            # canonical bytes of one parsed record
    return json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")

def validate(doc):
    # stage: shape (schema, keys, types)
    _typ(doc, "obj", "$")
    if doc.get("schema") != "w57-batang/1": raise Deny("bad_schema")
    _keys(doc, TOP, "$")
    _typ(doc["metrics"], "list", "metrics")
    for i, x in enumerate(doc["metrics"]): _typ(x, "str", f"metrics[{i}]")
    _typ(doc["records"], "list", "records")
    for i, r in enumerate(doc["records"]):
        _typ(r, "obj", f"records[{i}]"); k = r.get("kind")
        _typ(k, "str", f"records[{i}].kind")
        keys = PRED_KEYS if k == "prediction" else INTV_KEYS if k == "intervention" else None
        if keys is None: raise Deny("bad_kind", f"records[{i}].kind")
        _keys(r, keys, f"records[{i}]")
        for kk in keys: _typ(r[kk], "int" if kk in ("tick", "start", "end") else "str", f"records[{i}].{kk}")
    _typ(doc["observations"], "list", "observations")
    for i, o in enumerate(doc["observations"]):
        _typ(o, "obj", f"observations[{i}]"); _keys(o, OBS_KEYS, f"observations[{i}]")
        _typ(o["metric"], "str", f"observations[{i}].metric"); _typ(o["tick"], "int", f"observations[{i}].tick"); _typ(o["value"], "str", f"observations[{i}].value")
    p = doc["params"]; _typ(p, "obj", "params"); _keys(p, PARAM_KEYS, "params")
    _typ(p["caretakers"], "list", "params.caretakers")
    for i, c in enumerate(p["caretakers"]): _typ(c, "str", f"params.caretakers[{i}]")
    for kk in PARAM_KEYS[1:]: _typ(p[kk], "int" if kk in ("now", "expiry_tick") else "str", f"params.{kk}")
    # stage: syntax
    metrics = [_re(ID_RE, x, f"metrics[{i}]") for i, x in enumerate(doc["metrics"])]
    recs = []
    for i, r in enumerate(doc["records"]):
        _re(ID_RE, r["id"], f"records[{i}].id"); _re(CT_RE, r["caretaker"], f"records[{i}].caretaker")
        _re(HEX_RE, r["prev_sha256"], f"records[{i}].prev_sha256")
        q = dict(r)
        if r["kind"] == "prediction":
            _re(ID_RE, r["intervention"], f"records[{i}].intervention"); _re(ID_RE, r["metric"], f"records[{i}].metric")
            q["size"] = _rat(r["size"], f"records[{i}].size"); q["tol"] = _rat(r["tol"], f"records[{i}].tol")
        recs.append(q)
    obs = []
    for i, o in enumerate(doc["observations"]):
        _re(ID_RE, o["metric"], f"observations[{i}].metric")
        obs.append((o["metric"], o["tick"], None if o["value"] == "unmeasured" else _rat(o["value"], f"observations[{i}].value")))
    small = _rat(p["small_max"], "params.small_max"); band = _rat(p["failed_band"], "params.failed_band")
    registry = [_re(CT_RE, c, f"params.caretakers[{i}]") for i, c in enumerate(p["caretakers"])]
    # stage: counts / caps / grid
    lo, hi = CAPS["caretakers"]
    if not lo <= len(registry) <= hi: raise Deny("count_cap", "params.caretakers")
    if len(set(registry)) != len(registry): raise Deny("duplicate_id", "params.caretakers")
    cts = sorted(set(r["caretaker"] for r in recs))
    for name, n in (("records", len(recs)), ("observations", len(obs)), ("metrics", len(metrics)), ("caretakers", len(cts))):
        lo, hi = CAPS[name]
        if not lo <= n <= hi: raise Deny("count_cap", name)
    if len(recs) * len(metrics) > MAX_GRID: raise Deny("grid_too_large", f"{len(recs)}x{len(metrics)}>{MAX_GRID}")
    # stage: identity / refs / unknown caretaker / enums / policy
    ids = [r["id"] for r in recs]
    if len(set(ids)) != len(ids): raise Deny("duplicate_id", "records")
    if len(set(metrics)) != len(metrics): raise Deny("duplicate_id", "metrics")
    if len(set((m, t) for m, t, _ in obs)) != len(obs): raise Deny("duplicate_id", "observations")
    kinds = {r["id"]: r["kind"] for r in recs}
    for r in recs:
        if r["kind"] == "prediction":
            if kinds.get(r["intervention"]) != "intervention": raise Deny("unknown_ref", f"{r['id']}.intervention")
            if r["metric"] not in metrics: raise Deny("unknown_ref", f"{r['id']}.metric")
    for m, _, _ in obs:
        if m not in metrics: raise Deny("unknown_ref", f"observation metric {m}")
    for r in recs:
        if r["caretaker"] not in registry: raise Deny("unknown_caretaker", r["id"])
    for r in recs:
        if r["kind"] == "prediction":
            if r["direction"] not in DIRS: raise Deny("bad_enum", f"{r['id']}.direction")
            if r["falsifier"] not in FALS: raise Deny("bad_enum", f"{r['id']}.falsifier")
    if p["on_unmeasured"] != "HOLD": raise Deny("bad_on_unmeasured")
    if p["on_expiry"] not in ("HOLD", "ESCALATE"): raise Deny("bad_on_expiry")
    # stage: domain
    for r in recs:
        if r["kind"] == "prediction":
            if r["size"] < 0 or r["tol"] < 0: raise Deny("domain_error", f"{r['id']} size/tol")
            if r["direction"] == "flat" and r["size"] != 0: raise Deny("domain_error", f"{r['id']} flat size")
            if not r["start"] < r["end"]: raise Deny("domain_error", f"{r['id']} window")
    byid0 = {r["id"]: r for r in recs}; kinds0 = {r["id"]: r["kind"] for r in recs}
    for r in recs:
        if r["kind"] == "prediction" and kinds0.get(r["intervention"]) == "intervention" and r["start"] < byid0[r["intervention"]]["tick"]:
            raise Deny("window_before_intervention", r["id"])
    if not 0 <= band <= 1 or small < 0: raise Deny("domain_error", "params")
    # stage: chain (local sha256 prev-hash chain (no keys))
    prev = GENESIS
    for i, r in enumerate(doc["records"]):
        if r["prev_sha256"] != prev: raise Deny("chain_broken", f"records[{i}]")
        prev = hashlib.sha256(canon(r)).hexdigest()
    pos = {r["id"]: i for i, r in enumerate(recs)}; byid = {r["id"]: r for r in recs}
    for r in recs:
        if r["kind"] == "prediction":
            iv = byid[r["intervention"]]
            if pos[r["id"]] > pos[iv["id"]] or r["tick"] > iv["tick"] or r["caretaker"] != iv["caretaker"]:
                raise Deny("prediction_after_intervention", r["id"])
    return {"metrics": metrics, "recs": recs, "obs": {(m, t): v for m, t, v in obs}, "cts": cts, "now": p["now"],
            "registry": registry, "expiry": p["expiry_tick"], "small": small, "band": band, "on_expiry": p["on_expiry"], "head": prev}

STATS = {"max_bits": 0}
def chk(x):
    x = F(x); b = max(x.numerator.bit_length(), x.denominator.bit_length())
    if b > STATS["max_bits"]: STATS["max_bits"] = b
    if b > BIT_BUDGET: raise Deny("bit_budget_exceeded", str(b))
    return x

def judge(m, r):
    """-> (outcome, reason). Each prediction is judged alone; nothing is combined across caretakers."""
    if r["end"] > m["now"]: return ("UNDECIDABLE", "expired" if r["end"] > m["expiry"] else "window_open")
    a = m["obs"].get((r["metric"], r["start"]), "missing"); b = m["obs"].get((r["metric"], r["end"]), "missing")
    if a is None or b is None: return ("UNDECIDABLE", "unmeasured")
    if a == "missing" or b == "missing": return ("UNDECIDABLE", "missing_observation")
    delta = chk(b - a); size, tol = r["size"], r["tol"]
    if r["falsifier"] == "outside_band":
        exp = size if r["direction"] == "up" else -size if r["direction"] == "down" else F(0)
        return ("HELD", "within_band") if chk(abs(chk(delta - exp))) <= tol else ("FAILED", "outside_band")
    wrong = (r["direction"] == "up" and delta <= 0) or (r["direction"] == "down" and delta >= 0) or (r["direction"] == "flat" and abs(delta) > tol)
    return ("FAILED", "wrong_sign") if wrong else ("HELD", "sign_held")

def bucket(m, size):
    return "zero" if size == 0 else "small" if size <= m["small"] else "large"

def run(m):
    preds = [r for r in m["recs"] if r["kind"] == "prediction"]
    res = {r["id"]: judge(m, r) for r in preds}
    lines = []; reasons = [why for _, why in res.values()]; over = []
    for c in m["cts"]:                                   # fixed label order C1..C9; never sorted by any rate
        mine = [r for r in preds if r["caretaker"] == c]
        h = sum(1 for r in mine if res[r["id"]][0] == "HELD"); f = sum(1 for r in mine if res[r["id"]][0] == "FAILED")
        u = len(mine) - h - f
        rate = chk(F(f, h + f)) if h + f else None
        if rate is not None and rate > m["band"]: over.append(c)
        lines.append(f"caretaker {c} predictions={len(mine)} held={h} failed={f} undecidable={u} failed_rate={'n/a' if rate is None else rate}")
        for bk in ("zero", "small", "large"):
            sub = [r for r in mine if bucket(m, r["size"]) == bk]
            hb = sum(1 for r in sub if res[r["id"]][0] == "HELD"); fb = sum(1 for r in sub if res[r["id"]][0] == "FAILED")
            lines.append(f"  bucket {c} {bk}: n={len(sub)} held={hb} failed={fb} held_rate={'n/a' if hb + fb == 0 else chk(F(hb, hb + fb))}")
    if "unmeasured" in reasons: v = ("HOLD", "unmeasured")
    elif "expired" in reasons: v = (m["on_expiry"], "expired")
    elif over: v = ("ESCALATE", "method_review")
    elif any(o == "UNDECIDABLE" for o, _ in res.values()): v = ("HOLD", "undecidable")
    else: v = ("HEALTHY", "all_decided")
    out = [f"{v[0]} {v[1]}", f"chain_head={m['head']}", f"predictions={len(preds)} now={m['now']}"]
    out += [f"prediction {r['id']} {r['caretaker']} {res[r['id']][0]} {res[r['id']][1]}" for r in preds]
    out += lines
    if over: out.append("method_review_for=" + ",".join(over) + " (review of the prediction method, not of the person)")
    return v[0], out

def check_anchor(m, exp):
    """Optional caller-held expectations: a tail truncation or any length/tip change is DENY truncated."""
    if exp["count"] is not None and exp["count"] != len(m["recs"]): raise Deny("truncated", f"records {len(m['recs'])} != expect-count {exp['count']}")
    if exp["tip"] is not None and exp["tip"] != m["head"]: raise Deny("truncated", "chain tip != expect-tip")

def main(argv):
    try:
        doc, exp = load_doc(argv); m = validate(doc); check_anchor(m, exp); v, out = run(m)
    except Deny as d:
        sys.stderr.write(f"DENY {d.code}: {d.detail}\n"); return 2
    sys.stdout.write("\n".join(out) + "\n")
    return 0 if v == "HEALTHY" else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
