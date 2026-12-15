"""W57 mutant runner (stdlib, no network). Applies each source mutant to a TEMP COPY of proto.py, runs the listed
fixtures against the original and the mutant, and records KILLED/SURVIVED. Writes mutants.out into --out DIR.
Usage: python3 -B mutants.py --out DIR   (DIR must be outside raw/).
Kill rule: a run differs when the exit code changes, the DENY code changes, or (for non-DENY runs) stdout changes;
DENY detail text is ignored. S12 is killed by a dynamic open-time swap test (no static fixture can separate it)."""
import contextlib, hashlib, io, json, os, shutil, subprocess, sys, tempfile, types
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
OUTD = os.path.abspath(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else tempfile.mkdtemp(prefix="w57mut-")
if os.path.commonpath([OUTD, H]) == H: sys.exit("refusing to write inside raw/")
os.makedirs(OUTD, exist_ok=True)
SRC = open(os.path.join(H, "proto.py")).read()
RAT_SRC = [l for l in SRC.splitlines() if l.startswith("RAT_RE = ")][0]
WORK = tempfile.mkdtemp(prefix="w57mutwork-", dir=OUTD)
shutil.copytree(os.path.join(H, "fixtures"), os.path.join(WORK, "fixtures"))
FXD = os.path.join(WORK, "fixtures")

def chain(recs):
    prev = "0" * 64; res = []
    for r in recs:
        r = dict(r); r["prev_sha256"] = prev; res.append(r); prev = hashlib.sha256(json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()
    return res
def rechained(name, f, out_name):
    d = json.load(open(os.path.join(FXD, name)))
    recs = [{k: v for k, v in r.items() if k != "prev_sha256"} for r in d["records"]]; f(d, recs); d["records"] = chain(recs)
    json.dump(d, open(os.path.join(FXD, out_name), "w"), indent=1)
rechained("s1_healthy.json", lambda d, r: r[1].update(caretaker="C2"), "mut_caretaker_mismatch.json")
rechained("s1_healthy.json", lambda d, r: r[0].update(start=5), "mut_window_before_intervention.json")
json.dump(json.load(open(os.path.join(FXD, "s1_healthy.json"))), open(os.path.join(FXD, "mut_bucket_small_eq.json"), "w"))   # p1 C1 up size 1/10 = small_max
d = json.load(open(os.path.join(FXD, "s1_healthy.json")))
miss = json.loads(json.dumps(d)); miss["observations"] = [o for o in miss["observations"] if not (o["metric"] == "visits" and o["tick"] == 20)]
json.dump(miss, open(os.path.join(FXD, "mut_missing_observation.json"), "w"), indent=1)
good = open(os.path.join(FXD, "s1_healthy.json"), "rb").read()
open(os.path.join(FXD, "mut_bom_bad_utf8.json"), "wb").write(b"\xef\xbb\xbf" + good[:5] + b"\xff" + good[6:])

def run(proto, fx, extra=()):
    r = subprocess.run([sys.executable, "-B", proto, os.path.join(FXD, fx)] + list(extra), capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr

SPEC = [  # (id, name, [(old, new)], [(fixture, extra args)])
 ("S01", "genesis constant changed", [('GENESIS = "0" * 64', 'GENESIS = "1" * 64')], [("s1_healthy.json", ())]),
 ("S02", "canonical bytes without sort_keys", [("json.dumps(rec, sort_keys=True,", "json.dumps(rec, sort_keys=False,")], [("s1_healthy.json", ())]),
 ("S03", "prediction-after check by tick only, not file position", [('if pos[r["id"]] > pos[iv["id"]] or r["tick"]', 'if r["tick"]')], [("deny_pred_after_intv_in_chain.json", ())]),
 ("S04", "caretaker mismatch accepted", [(' or r["caretaker"] != iv["caretaker"]:', ':')], [("mut_caretaker_mismatch.json", ())]),
 ("S05", "window-before-intervention accepted", [('raise Deny("window_before_intervention", r["id"])', 'noop = 0')], [("mut_window_before_intervention.json", ())]),
 ("S06", "missing observation treated as 0", [('if a == "missing" or b == "missing": return ("UNDECIDABLE", "missing_observation")', 'a = F(0) if a == "missing" else a; b = F(0) if b == "missing" else b')], [("mut_missing_observation.json", ())]),
 ("S07", "bucket boundary small <= changed to <", ['size <= m["small"]', 'size < m["small"]'], [("mut_bucket_small_eq.json", ())]),
 ("S08", "failed_rate denominator including undecidable", ['chk(F(f, h + f)) if h + f else None', 'chk(F(f, len(mine))) if mine else None'], [("s3_hold_unmeasured.json", ()), ("s4_hold_window_open.json", ())]),
 ("S09", "output sorted by failed rate", ['for c in m["cts"]:                                   #', 'for c in sorted(m["cts"], key=lambda c: -sum(1 for r in preds if r["caretaker"] == c and res[r["id"]][0] == "FAILED")):   #'], [("h4_rate_order_differs.json", ())]),
 ("S10", "bool accepted as an int tick", [('"int": type(x) is int,', '"int": type(x) is int or type(x) is bool,')], [("deny_bool_tick.json", ())]),
 ("S11", "O_NOFOLLOW dropped", ["os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW", "os.O_RDONLY | os.O_NONBLOCK"], [("@symlink", ())]),
 ("S12", "path stat used in place of fd fstat", [("stat.S_ISREG(os.fstat(fd).st_mode)", "stat.S_ISREG(os.stat(path).st_mode)")], [("@toctou_A", ()), ("@toctou_B", ())]),
 ("S13", "BOM check moved after decode (strict decode)", [('if data.startswith(b"\\xef\\xbb\\xbf"): raise Deny("bom_rejected")\n    try: text = data.decode("utf-8", errors="strict")\n    except UnicodeDecodeError: raise Deny("bad_utf8")',
                                                            'try: text = data.decode("utf-8", errors="strict")\n    except UnicodeDecodeError: raise Deny("bad_utf8")\n    if data.startswith(b"\\xef\\xbb\\xbf"): raise Deny("bom_rejected")')], [("mut_bom_bad_utf8.json", ()), ("deny_bom.json", ())]),
 ("S14a", "object_pairs_hook removed", [("object_pairs_hook=_pairs, ", "")], [("deny_float_then_dup.json", ())]),
 ("S14b", "parse_constant removed", [("parse_constant=_const, ", "")], [("deny_dup_then_nan.json", ())]),
 ("S14c", "parse_int removed", [("parse_int=_int, ", "")], [("deny_dup_then_negative.json", ()), ("cap_int_over.json", ())]),
 ("S15", "grid_too_large removed", [('if len(recs) * len(metrics) > MAX_GRID:', 'if False:')], [("cap_grid_over.json", ())]),
 ("S16", "on_expiry accepting HEALTHY", [('p["on_expiry"] not in ("HOLD", "ESCALATE")', 'p["on_expiry"] not in ("HOLD", "ESCALATE", "HEALTHY")')], [("mut_on_expiry_healthy.json", ())]),
]
d = json.load(open(os.path.join(FXD, "s5_expired_on_expiry_escalate.json"))); d["params"]["on_expiry"] = "HEALTHY"
json.dump(d, open(os.path.join(FXD, "mut_on_expiry_healthy.json"), "w"), indent=1)
# symlink fixtures
os.symlink(os.path.join(FXD, "s1_healthy.json"), os.path.join(FXD, "@symlink"))
os.mkdir(os.path.join(FXD, "@dir")); os.symlink(os.path.join(FXD, "@dir"), os.path.join(FXD, "@dirsymlink"))

# bucket fixture check: C2 p2 flat size 0 -> set an 'up' prediction size to small_max
dd = json.load(open(os.path.join(FXD, "mut_bucket_small_eq.json")))
lines = []
def say(s): lines.append(s); print(s)
orig = os.path.join(H, "proto.py")
CAP = [  # cap mutants from the reviewer's cap list (17)
 ("C01", "bytes >= instead of >", [("if len(data) > MAX_BYTES:", "if len(data) >= MAX_BYTES:")], ["cap_bytes_at.json"]),
 ("C02", "bytes cap+1", [("MAX_BYTES = 65536;", "MAX_BYTES = 65537;")], ["cap_bytes_over.json"]),
 ("C03", "depth >= instead of >", [("if depth_scan(text) > MAX_DEPTH:", "if depth_scan(text) >= MAX_DEPTH:")], ["cap_depth_at.json"]),
 ("C04", "depth cap+1", [("MAX_DEPTH = 3;", "MAX_DEPTH = 4;")], ["cap_depth_over.json"]),
 ("C05", "count hi < instead of <=", [("if not lo <= n <= hi: raise Deny(\"count_cap\", name)", "if not lo <= n < hi: raise Deny(\"count_cap\", name)")], ["cap_records_at.json", "cap_obs_at.json"]),
 ("C06", "count hi+1", [('CAPS = {"records": (1, 64), "observations": (0, 256), "metrics": (1, 8), "caretakers": (1, 3)}', 'CAPS = {"records": (1, 65), "observations": (0, 257), "metrics": (1, 9), "caretakers": (1, 4)}')], ["cap_records_over.json", "cap_obs_over.json", "cap_metrics_over.json", "cap_caretakers_over.json"]),
 ("C07", "grid >= instead of >", [("> MAX_GRID: raise", ">= MAX_GRID: raise")], ["cap_grid_at.json"]),
 ("C08", "grid cap 257", [("MAX_GRID = 256", "MAX_GRID = 257")], ["cap_grid_over.json"]),
 ("C09", "grid cap 263", [("MAX_GRID = 256", "MAX_GRID = 263")], ["cap_grid_over.json"]),
 ("C10", "grid check removed", [('if len(recs) * len(metrics) > MAX_GRID:', 'if False:')], ["cap_grid_over.json"]),
 ("C11", "int digits 5", [("[1-9][0-9]{0,3})", "[1-9][0-9]{0,4})")], ["cap_int_over.json"]),
 ("C12", "int digits 3", [("[1-9][0-9]{0,3})", "[1-9][0-9]{0,2})")], ["cap_int_at.json"]),
 ("C13", "rational 4 digits", [(RAT_SRC, RAT_SRC.replace("{0,2}", "{0,3}"))], ["cap_rat_over.json"]),
 ("C14", "rational 2 digits", [("(/[1-9][0-9]{0,2})?", "(/[1-9][0-9]{0,1})?"), ("(0|[1-9][0-9]{0,2})(", "(0|[1-9][0-9]{0,1})(")], ["cap_rat_at.json"]),
 ("C15", "rational denominator 4 digits only", [("(/[1-9][0-9]{0,2})?", "(/[1-9][0-9]{0,3})?")], ["cap_rat_den_over.json"]),
 ("C16", "id length 33", [("[a-z0-9_-]{0,31}", "[a-z0-9_-]{0,32}")], ["cap_id_over.json"]),
 ("C17", "id length 31", [("[a-z0-9_-]{0,31}", "[a-z0-9_-]{0,30}")], ["cap_id_at.json"]),
]
EQUIV = {"C08": "257 is prime, so no input with records<=64 reaches grid 257; only the DENY detail text differs"}
def sig(r):
    rc, out, err = r
    return (rc, err.split(":")[0]) if err.startswith("DENY ") else (rc, out)
GOOD = open(os.path.join(FXD, "s1_healthy.json"), "rb").read()
def toctou(src, name, kind):
    """Swap the path right after os.open returns, before the type check. A: regular file -> FIFO. B: FIFO holding valid JSON -> regular file."""
    d = tempfile.mkdtemp(prefix="toctou-", dir=WORK); p = os.path.join(d, "in.json")
    if kind == "A":
        open(p, "wb").write(GOOD)
        def swap():
            f = os.path.join(d, "f"); os.mkfifo(f); os.replace(f, p)
    else:
        os.mkfifo(p)
        def swap():
            w = os.open(p, os.O_WRONLY | os.O_NONBLOCK); os.write(w, GOOD); os.close(w)
            r = os.path.join(d, "r"); open(r, "wb").write(GOOD); os.replace(r, p)
    mod = types.ModuleType(name); mod.__file__ = name; exec(compile(src, name, "exec"), mod.__dict__)
    real = os.open; fired = []
    def hooked(q, flags, *a, **k):
        fd = real(q, flags, *a, **k)
        if q == p and not fired: fired.append(1); swap()
        return fd
    out, err = io.StringIO(), io.StringIO(); os.open = hooked
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err): rc = mod.main([p])
    finally: os.open = real; shutil.rmtree(d)
    return rc, out.getvalue(), err.getvalue()
def evaluate(group, items):
    killed = 0
    for mid, name, reps, fxs in items:
        src = SRC; applied = True
        for old, new in ([(reps[i], reps[i+1]) for i in range(0, len(reps), 2)] if reps and isinstance(reps[0], str) else reps):
            if old not in src: applied = False
            src = src.replace(old, new)
        mp = os.path.join(WORK, f"proto_{mid}.py"); open(mp, "w").write(src)
        diffs = []
        for item in fxs:
            fx, extra = item if isinstance(item, tuple) else (item, ())
            if fx.startswith("@toctou_"):
                a = toctou(SRC, "orig_" + fx, fx[-1]); b = toctou(src, mid + fx, fx[-1])
            else:
                a = run(orig, fx, extra); b = run(mp, fx, extra)
            if sig(a) != sig(b): diffs.append(f"{fx}: orig exit {a[0]} {(a[2] or a[1]).splitlines()[0]!r} -> mutant exit {b[0]} {(b[2] or b[1]).splitlines()[0]!r}")
        if mid in EQUIV:
            say(f"   {mid} {name:52s} EQUIVALENT (excluded) | {EQUIV[mid]}"); continue
        k = applied and bool(diffs); killed += k
        say(f"   {mid} {name:52s} {'KILLED' if k else 'SURVIVED'}{'' if applied else ' (pattern not found)'} | " + ("; ".join(diffs) if diffs else "no output change"))
    return killed
say("== spec mutants (PACK section 2.9 list of 16; S14 has three sub-mutants, each run)")
ks = evaluate("spec", SPEC)
say(f"spec mutant runs killed: {ks}/{len(SPEC)}")
say("== cap mutants (the reviewer's 17; C08 is equivalent and excluded)")
kc = evaluate("cap", CAP)
say(f"cap mutant runs killed: {kc}/{len(CAP) - len(EQUIV)} (equivalent excluded: {', '.join(sorted(EQUIV))})")
open(os.path.join(OUTD, "mutants.out"), "w").write("\n".join(lines) + "\n")
shutil.rmtree(WORK)
