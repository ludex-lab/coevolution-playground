"""W57 check driver (stdlib, no network). Builds fixtures (chain computed here), runs the CLI on each, writes
pinned/*.out, cap at/over table, DENY map, oracle, mutants and bit corners to check.out."""
import copy, hashlib, json, os, subprocess, sys, tempfile
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import proto as P
from fractions import Fraction as F
# F10: outputs go to --out DIR (default: a fresh temp dir); raw/ is only read, never rewritten.
OUTD = os.path.abspath(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else tempfile.mkdtemp(prefix="w57check-")
if os.path.commonpath([OUTD, H]) == H: sys.exit("refusing to write inside raw/; use --out outside it")
FX = os.path.join(OUTD, "fixtures"); PN = os.path.join(OUTD, "pinned"); os.makedirs(FX, exist_ok=True); os.makedirs(PN, exist_ok=True)
out = []
def say(s=""): out.append(s); print(s)
def cli(path, extra=()):
    r = subprocess.run([sys.executable, "-B", os.path.join(H, "proto.py"), path] + list(extra), capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr
def chain(recs):
    prev = P.GENESIS; res = []
    for r in recs:
        r = dict(r); r["prev_sha256"] = prev; res.append(r); prev = hashlib.sha256(P.canon(r)).hexdigest()
    return res
def pred(i, c, iv, metric, d, size, tol, start, end, fal="outside_band", tick=None):
    return {"kind": "prediction", "id": i, "caretaker": c, "tick": tick if tick is not None else start - 1, "intervention": iv, "metric": metric,
            "direction": d, "size": size, "tol": tol, "start": start, "end": end, "falsifier": fal}
def intv(i, c, tick): return {"kind": "intervention", "id": i, "caretaker": c, "tick": tick}
def doc(recs, obs, metrics=("calm", "chores", "visits"), now=100, **kw):
    p = {"caretakers": ["C1", "C2", "C3"], "now": now, "expiry_tick": 200, "small_max": "1/10", "failed_band": "1/2", "on_unmeasured": "HOLD", "on_expiry": "HOLD"}; p.update(kw)
    return {"schema": "w57-batang/1", "metrics": list(metrics), "records": chain(recs), "observations": obs, "params": p}
def ob(m, t, v): return {"metric": m, "tick": t, "value": v}
def put(name, d=None, raw=None):
    path = os.path.join(FX, name)
    with open(path, "wb") as fh: fh.write(raw if raw is not None else (json.dumps(d, indent=1) + "\n").encode())
    return path
# shared synthetic observations (ticks 10..60)
OBS = [ob("calm", 10, "1/2"), ob("calm", 20, "3/5"), ob("calm", 30, "7/10"), ob("chores", 10, "2"), ob("chores", 20, "2"),
       ob("chores", 30, "9/5"), ob("visits", 10, "4"), ob("visits", 20, "5"), ob("visits", 30, "5")]
BASE = [pred("p1", "C1", "i1", "calm", "up", "1/10", "1/20", 10, 20), intv("i1", "C1", 10),
        pred("p2", "C2", "i2", "chores", "flat", "0", "0", 10, 20), intv("i2", "C2", 10),
        pred("p3", "C3", "i3", "visits", "up", "1", "0", 10, 20, "wrong_sign"), intv("i3", "C3", 10),
        pred("p4", "C1", "i4", "calm", "up", "1/2", "1/20", 20, 30), intv("i4", "C1", 20)]
S = {}
S["s1_healthy"] = doc(BASE, OBS)
s2 = BASE + [pred("p5", "C2", "i5", "chores", "up", "1", "1/10", 20, 30), intv("i5", "C2", 20),
             pred("p6", "C2", "i6", "visits", "down", "1", "0", 20, 30, "wrong_sign"), intv("i6", "C2", 20)]
S["s2_escalate_method_review"] = doc(s2, OBS)
S["s3_hold_unmeasured"] = doc(BASE, [o if not (o["metric"] == "visits" and o["tick"] == 20) else ob("visits", 20, "unmeasured") for o in OBS])
S["s4_hold_window_open"] = doc(BASE + [pred("p7", "C3", "i7", "visits", "up", "1", "0", 30, 150), intv("i7", "C3", 30)], OBS)
S["s5_expired_on_expiry_escalate"] = doc(BASE + [pred("p8", "C3", "i8", "visits", "up", "1", "0", 30, 250), intv("i8", "C3", 30)], OBS, on_expiry="ESCALATE")
S["s6_goodhart_tiny"] = doc([pred(f"t{k}", "C1", f"j{k}", "chores", "flat", "0", "1/2", 10, 20) for k in range(1)] + [intv("j0", "C1", 10)] +
                            [pred("t1", "C2", "j1", "calm", "up", "1/10", "1/20", 10, 20), intv("j1", "C2", 10)], OBS)
S["s7_boundary_gap_equals_tol"] = doc([pred("b1", "C3", "k1", "calm", "up", "1/20", "1/20", 10, 20), intv("k1", "C3", 10)], OBS)
say("== pinned scenarios (python3 -B proto.py fixtures/<name>.json; stdout saved to pinned/<name>.out)")
for k, d in S.items():
    rc, so, se = cli(put(k + ".json", d)); open(os.path.join(PN, k + ".out"), "w").write(so)
    say(f"-- {k} exit={rc} stderr_lines={len(se.splitlines())}")
    for line in so.splitlines(): say("   " + line)

# ---- DENY map
good = S["s1_healthy"]; txt = json.dumps(good)
def mut(f):
    d = copy.deepcopy(good); f(d); return d
def rechain(f):
    recs = [{k: v for k, v in r.items() if k != "prev_sha256"} for r in good["records"]]; f(recs)
    d = copy.deepcopy(good); d["records"] = chain(recs); return d
cases = [
 ("bad_argv", None), ("io_error", os.path.join(FX, "missing.json")),
 ("input_too_large", put("deny_big.json", raw=b" " * 65537)),
 ("bom_rejected", put("deny_bom.json", raw=b"\xef\xbb\xbf" + txt.encode())),
 ("bad_utf8", put("deny_utf8.json", raw=b'{"schema":"\xff"}')),
 ("too_deep", put("deny_deep4.json", raw=b'{"a":[[{"b":1}]]}')),
 ("bad_json", put("deny_brackets_in_string.json", raw=b'{"x":"[[[[[[","y":')),
 ("non_finite", put("deny_dup_then_nan.json", raw=b'{"a":1,"a":NaN}')),
 ("bad_number", put("deny_dup_then_negative.json", raw=b'{"a":1,"a":-5}')),
 ("duplicate_key", put("deny_dup_closes_before_nan.json", raw=b'{"o":{"a":1,"a":2},"b":NaN}')),
 ("duplicate_key", put("deny_float_then_dup.json", raw=b'{"a":1.5,"a":2}')),
 ("bad_schema", put("deny_schema.json", mut(lambda d: d.update(schema="w57-batang/2")))),
 ("unknown_key", put("deny_unk.json", mut(lambda d: d.update(extra="x")))),
 ("missing_field", put("deny_miss.json", mut(lambda d: d["params"].pop("now")))),
 ("bad_type", put("deny_bool_tick.json", mut(lambda d: d["records"][0].update(tick=True)))),
 ("bad_type", put("deny_int_size.json", mut(lambda d: d["records"][0].update(size=1)))),
 ("bad_type", put("deny_str_tick.json", mut(lambda d: d["records"][0].update(tick="9")))),
 ("bad_type", put("deny_float_now.json", raw=txt.replace('"now": 100', '"now": 100.0').encode())),
 ("bad_rational", put("deny_unicode_digit.json", mut(lambda d: d["records"][0].update(size="\u0661/10")))),
 ("bad_id", put("deny_caretaker_name.json", mut(lambda d: d["records"][0].update(caretaker="Mina")))),
 ("bad_id", put("deny_bad_hex.json", mut(lambda d: d["records"][0].update(prev_sha256="G" * 64)))),
 ("unknown_caretaker", put("deny_unknown_caretaker.json", rechain(lambda r: [x.update(caretaker="C" + str(int(x["caretaker"][1]) + 6)) for x in r]))),
         ("count_cap", put("deny_registry4.json", mut(lambda d: d["params"].update(caretakers=["C1", "C2", "C3", "C4"])))),
         ("count_cap", put("deny_caretakers4.json", rechain(lambda r: r.extend([pred("p9", "C4", "i9", "calm", "up", "0", "1", 10, 20), intv("i9", "C4", 10)])))),
 ("duplicate_id", put("deny_dupid.json", rechain(lambda r: r[2].update(id="p1")))),
 ("duplicate_id", put("deny_dual_dupid_and_bad_direction.json", rechain(lambda r: r[2].update(id="p1", direction="sideways")))),
 ("unknown_ref", put("deny_unknown_metric.json", rechain(lambda r: r[0].update(metric="mood")))),
 ("bad_enum", put("deny_bad_direction.json", rechain(lambda r: r[0].update(direction="sideways")))),
 ("bad_kind", put("deny_bad_kind.json", rechain(lambda r: r[0].update(kind="note")))),
 ("bad_on_unmeasured", put("deny_onu.json", mut(lambda d: d["params"].update(on_unmeasured="HEALTHY")))),
 ("bad_on_expiry", put("deny_on_expiry.json", mut(lambda d: d["params"].update(on_expiry="HEALTHY")))),
 ("domain_error", put("deny_flat_nonzero.json", rechain(lambda r: r[2].update(size="1/2")))),
 ("chain_broken", put("deny_edit_size.json", mut(lambda d: d["records"][0].update(size="1/20")))),
 ("chain_broken", put("deny_delete_record.json", mut(lambda d: d["records"].pop(2)))),
 ("chain_broken", put("deny_reorder.json", mut(lambda d: d["records"].insert(0, d["records"].pop(1))))),
 ("chain_broken", put("deny_dual_edit_tick_after_intervention.json", mut(lambda d: d["records"][0].update(tick=50)))),
 ("prediction_after_intervention", put("deny_pred_tick_after_intv.json", rechain(lambda r: r[0].update(tick=11)))),
 ("prediction_after_intervention", put("deny_pred_after_intv_in_chain.json", rechain(lambda r: r.insert(1, r.pop(0))))),
]
say("== DENY map: expected -> got | exit | stdout bytes | stderr lines | fixture")
ok = True
for exp, path in cases:
    r = subprocess.run([sys.executable, "-B", os.path.join(H, "proto.py")] + ([path] if path else []), capture_output=True, text=True)
    got = r.stderr.split(":")[0].replace("DENY ", "") if r.stderr else "-"
    ok &= got == exp and r.returncode == 2 and r.stdout == "" and len(r.stderr.splitlines()) == 1
    say(f"   {exp:30s} -> {got:30s} | {r.returncode} | {len(r.stdout)} | {len(r.stderr.splitlines())} | {os.path.basename(path) if path else '(no args)'}")
with tempfile.TemporaryDirectory() as td:
    reg = os.path.join(td, "r.json"); open(reg, "w").write(txt); os.symlink(reg, os.path.join(td, "l.json")); os.mkfifo(os.path.join(td, "f.json"))
    for nm in ("l.json", "f.json"):
        rc, so, se = cli(os.path.join(td, nm)); ok &= rc == 2 and se.startswith("DENY not_regular_file"); say(f"   not_regular_file ({nm}, temp dir) -> {se.strip()}")
saved = P.BIT_BUDGET; P.BIT_BUDGET = 2; bb = None
try: P.run(P.validate(json.loads(txt)))
except P.Deny as e: bb = e.code
P.BIT_BUDGET = saved; ok &= bb == "bit_budget_exceeded"
say(f"   bit_budget_exceeded (BIT_BUDGET lowered to 2 on s1) -> {bb}")
codes = sorted(set(c for c, _ in cases) | {"not_regular_file", "bit_budget_exceeded"})
say(f"DENY codes exercised ({len(codes)}): {' '.join(codes)}")
say(f"DENY map all as expected: {ok}")

# ---- cap fixtures: exactly one mutant each (at cap accepted, over cap DENY)
def many(npairs, nmetrics=1, nobs=0, tick=10):
    ms = [f"m{k}" for k in range(nmetrics)]; recs = []
    for k in range(npairs):
        recs += [pred(f"p{k}", "C1", f"i{k}", ms[0], "up", "0", "1", tick, tick + 1), intv(f"i{k}", "C1", tick)]
    obs = [ob(ms[0], t, "0") for t in range(nobs)]
    return doc(recs, obs, metrics=ms)
def with_extra_intv(d):
    d["records"].append(chain(d["records"] + [intv("ix", "C1", 10)])[-1]); return d
def pad(d, size):
    b = json.dumps(d).encode(); return b + b" " * (size - len(b))
pairs = [
 ("bytes", "65536", lambda: put("cap_bytes_at.json", raw=pad(good, 65536)), "65537", lambda: put("cap_bytes_over.json", raw=pad(good, 65537)), "input_too_large"),
 ("depth", "3", lambda: put("cap_depth_at.json", good), "4", lambda: put("cap_depth_over.json", raw=txt.replace('"observations": [', '"observations": [[[]],', 1).encode()), "too_deep"),
 ("records", "64", lambda: put("cap_records_at.json", many(32)), "65", lambda: put("cap_records_over.json", (lambda d: (d["records"].append(chain(d["records"] + [intv("ix", "C1", 10)])[-1]), d)[1])(many(32))), "count_cap"),
 ("observations", "256", lambda: put("cap_obs_at.json", many(1, nobs=256)), "257", lambda: put("cap_obs_over.json", (lambda d: (d["observations"].append(ob("m0", 256, "0")), d)[1])(many(1, nobs=256))), "count_cap"),
 ("metrics", "8", lambda: put("cap_metrics_at.json", many(1, nmetrics=8)), "9", lambda: put("cap_metrics_over.json", many(1, nmetrics=9)), "count_cap"),
 ("caretakers (registry)", "3", lambda: put("cap_caretakers_at.json", good), "4", lambda: put("cap_caretakers_over.json", mut(lambda d: d["params"].update(caretakers=["C1", "C2", "C3", "C4"]))), "count_cap"),
 ("grid records x metrics", "32x8=256", lambda: put("cap_grid_at.json", many(16, nmetrics=8)), "43x6=258 (cap+1)", lambda: put("cap_grid_over.json", with_extra_intv(many(21, nmetrics=6))), "grid_too_large"),
 ("int digits", "9999", lambda: put("cap_int_at.json", mut(lambda d: d["params"].update(expiry_tick=9999))), "10000", lambda: put("cap_int_over.json", raw=txt.replace('"expiry_tick": 200', '"expiry_tick": 10000').encode()), "bad_number"),
 ("rational part", "999", lambda: put("cap_rat_at.json", rechain(lambda r: r[0].update(tol="999/999"))), "1000", lambda: put("cap_rat_over.json", rechain(lambda r: r[0].update(tol="1000/999"))), "bad_rational"),
 ("id length", "32", lambda: put("cap_id_at.json", rechain(lambda r: [r[0].update(id="p" * 32), None])), "33", lambda: put("cap_id_over.json", rechain(lambda r: r[0].update(id="p" * 33))), "bad_id"),
]
say("== cap fixtures: at cap -> accepted (exit 0/1), cap+1 mutant -> DENY")
capok = True
for name, at, fa, ov, fo, code in pairs:
    pa = fa(); po = fo(); ra = cli(pa); ro = cli(po)
    gota = ra[1].split()[0] if ra[1] else ra[2].strip(); goto = ro[2].split(":")[0].replace("DENY ", "") if ro[2] else ro[1].split()[0]
    good_row = ra[0] in (0, 1) and ro[0] == 2 and goto == code; capok &= good_row
    say(f"   {name:24s} at={at:10s} -> exit {ra[0]} {gota:10s} | over={ov} -> exit {ro[0]} {goto} | {os.path.basename(pa)} / {os.path.basename(po)} | ok={good_row}")
say(f"cap table all as expected: {capok}")

UNDER = [
 ("bytes", "65535", lambda: put("cap_bytes_under.json", raw=pad(good, 65535))),
 ("records", "63", lambda: put("cap_records_under.json", with_extra_intv(many(31)))),
 ("observations", "255", lambda: put("cap_obs_under.json", many(1, nobs=255))),
 ("grid records x metrics", "51x5=255", lambda: put("cap_grid_under.json", with_extra_intv(many(25, nmetrics=5)))),
 ("depth", "2 (document without any list content is impossible; 3 is the minimum)", None),
]
say("== cap-1 fixtures (must be accepted, exit 0/1)")
for name, val, f in UNDER:
    if f is None: say(f"   {name:24s} {val}"); continue
    r = cli(f()); okc = r[0] in (0, 1); capok &= okc
    say(f"   {name:24s} under={val:10s} -> exit {r[0]} {r[1].split()[0] if r[1] else r[2].strip()} | {os.path.basename(f.__code__.co_consts[1]) if False else ''}ok={okc}")
r = cli(put("cap_rat_den_over.json", rechain(lambda r: r[0].update(tol="999/1000"))))
say(f"   rational denominator over=1000 -> exit {r[0]} {r[2].strip()} | cap_rat_den_over.json | ok={r[0] == 2 and r[2].startswith('DENY bad_rational')}")
capok &= r[0] == 2 and r[2].startswith("DENY bad_rational")
say(f"cap table (incl. cap-1 and denominator over) all as expected: {capok}")

# ---- anchor arguments (D3)
say("== anchor arguments: --expect-count N / --expect-tip SHA256 (mismatch -> DENY truncated)")
s1 = S["s1_healthy"]; n1 = len(s1["records"]); tip1 = P.validate(json.loads(json.dumps(s1)))["head"]
tail = copy.deepcopy(s1); tail["records"] = tail["records"][:-2]
pt = put("trunc_tail_pair_removed.json", tail)
one = copy.deepcopy(s1); one["records"] = one["records"][:-1]
po = put("trunc_tail_one_removed.json", one)
rw = copy.deepcopy(s1)
for r in rw["records"]: r["caretaker"] = "C" + str(int(r["caretaker"][1]) % 3 + 1)
rw["records"] = chain([{k: v for k, v in r.items() if k != "prev_sha256"} for r in rw["records"]])
pr = put("rewrite_recomputed_chain.json", rw)
ANCH = [("s1 full, no anchor args", put("anchor_match_input.json", s1), (), "exit 0"),
        ("s1 full, matching count and tip", None, ("--expect-count", str(n1), "--expect-tip", tip1), "exit 0"),
        ("s1 full, count+1", None, ("--expect-count", str(n1 + 1)), "truncated"),
        ("s1 full, wrong tip", None, ("--expect-tip", "f" * 64), "truncated"),
        ("tail pair removed, no anchor args", pt, (), "accepted (undetected)"),
        ("tail pair removed, --expect-count", pt, ("--expect-count", str(n1)), "truncated"),
        ("tail pair removed, --expect-tip", pt, ("--expect-tip", tip1), "truncated"),
        ("tail one record removed, no anchor args", po, (), "unknown_ref"),
        ("tail one record removed, --expect-count", po, ("--expect-count", str(n1)), "unknown_ref"),
        ("full rewrite with recomputed chain, no anchor args", pr, (), "accepted (undetected)"),
        ("full rewrite with recomputed chain, --expect-tip", pr, ("--expect-tip", tip1), "truncated"),
        ("bad --expect-tip syntax", None, ("--expect-tip", "XYZ"), "bad_argv"),
        ("bad --expect-count syntax", None, ("--expect-count", "-1"), "bad_argv")]
ap = os.path.join(FX, "anchor_match_input.json")
for lab, path, extra, expd in ANCH:
    rc, so, se = cli(path or ap, extra)
    got = se.split(":")[0].replace("DENY ", "") if se else f"exit {rc}"
    if expd.startswith("accepted"): got = f"accepted (undetected)" if rc in (0, 1) else got
    say(f"   {lab:52s} -> exit {rc} {se.strip() or so.splitlines()[0]} | expected {expd} | ok={got == expd or (expd == 'exit 0' and rc == 0)}")
say(f"   s1 records={n1} tip={tip1}")

# ---- dual-DENY fixtures, one per stage-boundary tie
say("== dual-DENY fixtures (two codes triggered by one input; winner = earlier stage)")
DUAL = [
 ("deny_dual_unk_and_miss.json", mut(lambda d: (d.update(extra="x"), d["params"].pop("now"))), "unknown_key", "unknown_key before missing_field"),
 ("deny_dual_miss_and_type.json", mut(lambda d: (d["records"][0].pop("tol"), d["records"][1].update(tick=True))), "missing_field", "missing_field before bad_type"),
 ("deny_dual_bad_kind_and_bad_id.json", rechain(lambda r: r[0].update(kind="note", id="P1")), "bad_kind", "bad_kind before syntax"),
 ("deny_dual_dupid_and_bad_direction.json", None, "duplicate_id", "duplicate_id before bad_enum"),
 ("deny_dual_unknown_caretaker_and_bad_direction.json", rechain(lambda r: (r[0].update(caretaker="C7", direction="sideways"), r[1].update(caretaker="C7"), r[6].update(caretaker="C7"), r[7].update(caretaker="C7"))), "unknown_caretaker", "unknown_caretaker before bad_enum"),
 ("deny_dual_domain_and_chain.json", mut(lambda d: d["records"][2].update(size="1/2")), "domain_error", "domain_error before chain_broken (edited flat size, chain not recomputed)"),
 ("deny_dual_edit_tick_after_intervention.json", None, "chain_broken", "chain_broken before prediction_after_intervention"),
 ("deny_dual_after_and_window_before.json", rechain(lambda r: r[0].update(tick=11, start=5)), "window_before_intervention", "window_before_intervention (domain stage) before chain and order checks"),
 ("deny_dual_truncated_and_bit.json", None, "truncated", "truncated before bit_budget_exceeded"),
]
for name, d, expd, note in DUAL:
    path = os.path.join(FX, name) if d is None else put(name, d)
    if name == "deny_dual_truncated_and_bit.json":
        src = open(os.path.join(H, "proto.py")).read().replace("BIT_BUDGET = 32;", "BIT_BUDGET = 2;")
        with tempfile.TemporaryDirectory() as td:
            mp = os.path.join(td, "proto_lowbudget.py"); open(mp, "w").write(src)
            rr = subprocess.run([sys.executable, "-B", mp, ap, "--expect-count", str(n1 + 1)], capture_output=True, text=True)
        rc, so, se = rr.returncode, rr.stdout, rr.stderr
    else: rc, so, se = cli(path)
    got = se.split(":")[0].replace("DENY ", "") if se else "-"
    say(f"   {name:52s} -> exit {rc} {se.strip()} | expected {expd} | {note} | ok={got == expd and rc == 2 and so == ''}")

# ---- H4: caretakers never ranked or combined
say("== H4 check: per-caretaker rows in fixed label order even when failed rates would sort differently")
h4 = doc([pred("q1", "C1", "k1", "calm", "up", "1/10", "1/20", 10, 20), intv("k1", "C1", 10),
          pred("q2", "C2", "k2", "calm", "down", "1", "0", 10, 20), intv("k2", "C2", 10),
          pred("q3", "C3", "k3", "chores", "up", "1", "0", 10, 20), intv("k3", "C3", 10)], OBS)
p8 = put("h4_rate_order_differs.json", h4); rc, so, se = cli(p8); open(os.path.join(PN, "h4_rate_order_differs.out"), "w").write(so)
rows = [l for l in so.splitlines() if l.startswith("caretaker ")]
labels = [l.split()[1] for l in rows]
rates = [dict(x.split("=") for x in l.split()[2:])["failed_rate"] for l in rows]
by_rate = [lb for _, lb in sorted(zip([F(x) if x != "n/a" else F(-1) for x in rates], labels), reverse=True)]
bad_words = [w for w in ("rank", "order_by", "score", "overall", "total_failed_rate", "combined") if w in so.lower()]
say(f"   exit {rc} first line {so.splitlines()[0]} | row order {labels} | failed rates {rates} | order if sorted by failed rate desc {by_rate}")
say(f"   rows in fixed label order: {labels == sorted(labels)}; rate-sorted order differs (fixture is discriminating): {by_rate != labels}; ranking/combining fields present: {bad_words}")
for l in rows: say("   " + l)

# ---- independent oracle: integer cross-multiplication judge
def oracle(m, r):
    if r["end"] > m["now"]: return "UNDECIDABLE"
    a = m["obs"].get((r["metric"], r["start"]), "x"); b = m["obs"].get((r["metric"], r["end"]), "x")
    if a in (None, "x") or b in (None, "x"): return "UNDECIDABLE"
    an, ad, bn, bd = a.numerator, a.denominator, b.numerator, b.denominator
    dn, dd = bn * ad - an * bd, ad * bd
    if r["falsifier"] == "outside_band":
        s = {"up": 1, "down": -1, "flat": 0}[r["direction"]]; en, ed = s * r["size"].numerator, r["size"].denominator
        gn, gd = dn * ed - en * dd, dd * ed
        return "HELD" if abs(gn) * r["tol"].denominator <= r["tol"].numerator * gd else "FAILED"
    if r["direction"] == "up": return "FAILED" if dn <= 0 else "HELD"
    if r["direction"] == "down": return "FAILED" if dn >= 0 else "HELD"
    return "FAILED" if abs(dn) * r["tol"].denominator > r["tol"].numerator * dd else "HELD"
import random
rng = random.Random(5757); n = bad = 0
for _ in range(400):
    recs = []; obs = []
    for k in range(6):
        c = rng.choice(["C1", "C2", "C3"]); d = rng.choice(["up", "down", "flat"])
        size = "0" if d == "flat" else f"{rng.randint(0, 9)}/{rng.randint(1, 9)}"
        recs += [pred(f"p{k}", c, f"i{k}", "calm", d, size, f"{rng.randint(0, 5)}/{rng.randint(1, 9)}", 10 + k * 10, 20 + k * 10, rng.choice(["outside_band", "wrong_sign"])), intv(f"i{k}", c, 10 + k * 10)]
    for t in range(10, 80, 10): obs.append(ob("calm", t, f"{rng.choice(['', '-'])}{rng.randint(1, 99)}/{rng.randint(1, 99)}"))
    m = P.validate(json.loads(json.dumps(doc(recs, obs, metrics=["calm"], now=70))))
    for r in m["recs"]:
        if r["kind"] == "prediction": n += 1; bad += P.judge(m, r)[0] != oracle(m, r)
say(f"== independent integer oracle vs proto.judge: {n} predictions (400 seeded random.Random(5757) docs), mismatches: {bad}")
inv = True
for k, d in S.items():
    m = P.validate(json.loads(json.dumps(d))); v, lines = P.run(m)
    for ln in lines:
        if ln.startswith("caretaker "):
            f = dict(x.split("=") for x in ln.split()[2:]); inv &= int(f["held"]) + int(f["failed"]) + int(f["undecidable"]) == int(f["predictions"])
    d2 = copy.deepcopy(d); d2["observations"] = d2["observations"][::-1]
    inv &= P.run(P.validate(json.loads(json.dumps(d2))))[1] == lines
say(f"== invariants (held+failed+undecidable = predictions per caretaker; observation-order invariance): {inv}")

# ---- mutants
ref = {k: P.run(P.validate(json.loads(json.dumps(d))))[1] for k, d in S.items()}
oj, orun = P.judge, P.run
def m1(m, r):
    o = oj(m, r); return ("HELD", "x") if o[1] == "unmeasured" else o
def m2(m, r):
    r2 = dict(r); r2["tol"] = r["tol"] - F(1, 10**6) if r["tol"] > 0 else r["tol"]; return oj(m, r2)
def m3(m, r):
    m2_ = dict(m); m2_["now"] = m["now"] + 1000; return oj(m2_, r)
def m4(m, r):
    r2 = dict(r); r2["direction"] = {"up": "down", "down": "up", "flat": "flat"}[r["direction"]]; return oj(m, r2)
def m5(m):
    m2_ = dict(m); m2_["band"] = F(1); return orun(m2_)
say("== mutants (killed = some pinned scenario output differs)")
for name, attr, fn in (("unmeasured judged HELD", "judge", m1), ("tolerance <= becomes <", "judge", m2), ("window-open check dropped", "judge", m3),
                       ("direction sign flipped", "judge", m4), ("failed band ignored", "run", m5)):
    setattr(P, attr, fn)
    try: killed = any(P.run(P.validate(json.loads(json.dumps(d))))[1] != ref[k] for k, d in S.items())
    finally: P.judge, P.run = oj, orun
    say(f"   {name:28s} killed={killed}")
# chain mutant: hash check removed -> deny_edit_size accepted
src = open(os.path.join(H, "proto.py")).read().replace('if r["prev_sha256"] != prev: raise Deny("chain_broken", f"records[{i}]")', '0  # mutant')
with tempfile.TemporaryDirectory() as td:
    mp = os.path.join(td, "proto_mut.py"); open(mp, "w").write(src)
    r = subprocess.run([sys.executable, "-B", mp, os.path.join(FX, "deny_edit_size.json")], capture_output=True, text=True)
    say(f"   chain check removed          killed={r.returncode != 2}")

# ---- bit corners
say("== bit-growth corners (enforcement off): max numerator/denominator bits over every chk'd value (delta, gap, |gap|, rates)")
PR = [997, 991, 983, 977, 971, 967, 953, 947]
def corner(npairs):
    recs = []; obs = []
    for k in range(npairs):
        recs += [pred(f"p{k}", ["C1", "C2", "C3"][k % 3], f"i{k}", "calm", "up" if k % 2 else "down", f"{PR[k % 8] - 1}/{PR[(k + 1) % 8]}", f"{PR[(k + 2) % 8] - 3}/{PR[(k + 3) % 8]}", 2 * k, 2 * k + 1), intv(f"i{k}", ["C1", "C2", "C3"][k % 3], 2 * k)]
    for t in range(2 * npairs + 1): obs.append(ob("calm", t, f"-{PR[t % 8] - 2}/{PR[(t + 5) % 8]}" if t % 2 else f"{PR[(t + 3) % 8] - 5}/{PR[(t + 6) % 8]}"))
    return doc(recs, obs, metrics=["calm"], now=9999)
worst = 0
for npairs in (32, 16):
    m = P.validate(json.loads(json.dumps(corner(npairs)))); P.STATS["max_bits"] = 0; P.BIT_BUDGET = 10**9; P.run(m); P.BIT_BUDGET = saved
    worst = max(worst, P.STATS["max_bits"]); say(f"   corner records={2 * npairs} observations={2 * npairs + 1} (3-digit prime denominators): max_bits={P.STATS['max_bits']}")
ab = (999 ** 4 * 2).bit_length()
say(f"   analytic bound: |gap| = |b - a - e| has denominator <= 999^3 and numerator <= 3*999^3 (<= 32 bits); compared value tol <= 999/1; rates <= 64/64: {(3 * 999**3).bit_length()} bits")
say(f"   measured worst case = {worst} bits; BIT_BUDGET = {P.BIT_BUDGET}; equal to analytic bound: {P.BIT_BUDGET == (3 * 999**3).bit_length()}; measured <= budget: {worst <= P.BIT_BUDGET}")
open(os.path.join(OUTD, "check.out"), "w").write("\n".join(out) + "\n")
