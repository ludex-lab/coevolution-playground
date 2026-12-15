"""W58 check driver (stdlib, no network). Writes fixtures/, pinned/ and check.out only under --out DIR (outside the pack)."""
import copy, json, os, subprocess, sys, tempfile
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import proto as P
from mk import ev, doc
OUTD = os.path.abspath(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
if OUTD is None or OUTD == H or OUTD.startswith(H + os.sep): sys.exit("usage: check.py --out DIR (DIR must not be raw/ or inside it)")
FX = os.path.join(OUTD, "fixtures"); PN = os.path.join(OUTD, "pinned"); os.makedirs(FX, exist_ok=True); os.makedirs(PN, exist_ok=True)
out = []
def say(s=""): out.append(s); print(s)
def cli(path):
    r = subprocess.run([sys.executable, "-B", os.path.join(H, "proto.py"), path], capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr
def put(name, d=None, raw=None):
    p = os.path.join(FX, name)
    with open(p, "wb") as fh: fh.write(raw if raw is not None else (json.dumps(d, indent=1) + "\n").encode())
    return p

GROW = []
for w in range(6):
    GROW += [ev(w, "add", f"r{w}a", ["C1", "C2", "C3"][w % 3]), ev(w, "add", f"r{w}b", ["C3", "C1", "C2"][w % 3])]
GROW.append(ev(5, "cite", "r5a", "C1"))
BAL = [ev(0, "add", "a1", "C1"), ev(0, "add", "a2", "C2"), ev(1, "cite", "a1", "C1"),
       ev(2, "add", "a3", "C3"), ev(3, "retire", "a2", "C2"), ev(3, "cite", "a1", "C3"), ev(3, "cite", "a3", "C1"),
       ev(4, "add", "a4", "C2"), ev(4, "cite", "a3", "C2"), ev(5, "cite", "a1", "C1"), ev(5, "cite", "a4", "C3")]
H4 = [ev(0, "add", "b1", "C1"), ev(0, "add", "b2", "C1"), ev(0, "add", "b3", "C1"), ev(1, "add", "b4", "C2"),
      ev(2, "add", "b5", "C3"), ev(2, "add", "b6", "C3"), ev(3, "cite", "b1", "C1"), ev(3, "cite", "b5", "C3"), ev(3, "cite", "b4", "C2"), ev(3, "retire", "b6", "C3")]
LIVE = []
_live = []; _n = 0
for w in range(6):
    for _ in range(2): _n += 1; LIVE.append(ev(w, "add", f"r{_n}", "C1")); _live.append(f"r{_n}")
    LIVE += [ev(w, "cite", r, "C1") for r in _live]
    LIVE.append(ev(w, "retire", _live.pop(0), "C1"))
PROF = [ev(0, "add", f"d{i}", "C2") for i in range(8)] + [ev(w, "cite", f"d{i}", "C2") for w in range(1, 6) for i in range(8)]
def bnd(cc):
    e = [ev(0, "add", "a1", "C1"), ev(0, "add", "b1", "C2")]
    if cc: e.append(ev(cc, "cite", "a1", "C1"))
    e += [ev(w, "cite", "b1", "C2") for w in range(1, 6)]
    e.append(ev(4, "retire", "a1", "C1")); e.sort(key=lambda x: x["week"])
    return doc(e)
ORIG = doc([ev(0, "add", "a1", "C1"), ev(0, "add", "a2", "C2"), ev(1, "cite", "a1", "C1"), ev(2, "add", "a3", "C3"), ev(3, "retire", "a1", "C1"), ev(3, "cite", "a2", "C2"), ev(3, "cite", "a3", "C1"),
            ev(4, "add", "a4", "C2"), ev(4, "cite", "a3", "C2"), ev(5, "cite", "a2", "C1"), ev(5, "cite", "a4", "C3")])
ALLRET = [ev(0, "add", "c1", "C1"), ev(1, "retire", "c1", "C1")]
S = {"s1_healthy_balanced": doc(BAL), "s2_growth_no_sunset": doc(GROW), "s3_growth_with_sunset": doc(GROW, sunset="on"),
     "s4_hold_window_open": doc(BAL, as_of=5), "s5_hold_unmeasured": doc(ALLRET),
     "s6_expired_on_expiry_escalate": doc(BAL, as_of=5, expiry_week=4, on_expiry="ESCALATE"), "s7_label_order": doc(H4),
     "b0_no_cites": doc([ev(0, "add", f"d{i}", "C2") for i in range(8)], as_of=6),
     "s8_retire_live_review": doc(LIVE), "s9_proforma_cites": doc(PROF),
     "s1_original_pattern": ORIG, **{f"lb_age{4-cc}": bnd(cc) for cc in (4, 3, 2, 1, 0)}}
say("== pinned scenarios (python3 -B proto.py fixtures/<name>.json; stdout in pinned/<name>.out)")
for k, d in S.items():
    rc, so, se = cli(put(k + ".json", d)); open(os.path.join(PN, k + ".out"), "w").write(so)
    say(f"-- {k} exit={rc}")
    for line in so.splitlines(): say("   " + line)

# H1 measurement: active count non-decreasing across weeks in logs without any retire event
def active_series(name):
    return [int(l.split("active=")[1].split()[0]) for l in open(os.path.join(PN, name + ".out")) if l.startswith("week ")]
s2 = active_series("s2_growth_no_sunset"); s1 = active_series("s1_healthy_balanced")
say("== H1: logs without retire events have non-decreasing active counts")
say(f"   s2 active series {s2}: non-decreasing={all(b >= a for a, b in zip(s2, s2[1:]))}; s1 (has a retire) series {s1}: non-decreasing={all(b >= a for a, b in zip(s1, s1[1:]))}")
g2 = [l for l in open(os.path.join(PN, "s2_growth_no_sunset.out")) if l.startswith("week ")][-1].strip()
g3 = [l for l in open(os.path.join(PN, "s3_growth_with_sunset.out")) if l.startswith("week ")][-1].strip()
say("== H2: same growth log without and with sunset, final week")
say(f"   without: {g2}"); say(f"   with:    {g3}")

# independent oracle: recompute weekly rows with plain integers and cross-multiplication for the share comparison
def oracle_rows(d):
    evs = d["events"]; N = d["params"]["dead_weeks"]; W = d["params"]["as_of_week"]; rows = []
    act = {}
    for w in range(W):
        adds = rets = 0
        for e in evs:
            if e["week"] != w: continue
            if e["kind"] == "add": act[e["rule"]] = [w, None]; adds += 1
            elif e["kind"] == "cite": act[e["rule"]][1] = w
            elif e["kind"] == "retire": del act[e["rule"]]; rets += 1
        sun = 0
        if d["params"]["sunset"] == "on":
            for r in list(act):
                if (act[r][1] if act[r][1] is not None else act[r][0]) <= w - N: del act[r]; sun += 1
        dead = sum(1 for r in act if (act[r][1] if act[r][1] is not None else act[r][0]) <= w - N)
        rows.append((adds, rets, sun, len(act), dead))
    return rows
mism = 0; cnt = 0
for k, d in S.items():
    o = oracle_rows(d); lines = [l for l in open(os.path.join(PN, k + ".out")) if l.startswith("week ")]
    for (adds, rets, sun, n, dead), l in zip(o, lines):
        f = dict(x.split("=") for x in l.split()[2:]); cnt += 1
        mism += not (int(f["adds"]) == adds and int(f["retires"]) == rets and int(f["sunset_retires"]) == sun and int(f["active"]) == n and int(f["dead"]) == dead
                     and (f["dead_share"] == "n/a" if n == 0 else f["dead_share"] == str(P.F(dead, n))))
say(f"== independent oracle vs prototype weekly rows: {cnt} week rows, mismatches: {mism}")

# DENY map
good = S["s1_healthy_balanced"]; txt = json.dumps(good)
def mut(f):
    d = copy.deepcopy(good); f(d); return d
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
 ("bad_schema", put("deny_schema.json", mut(lambda d: d.update(schema="w58-rulebook/2")))),
 ("unknown_key", put("deny_unk.json", mut(lambda d: d.update(extra="x")))),
 ("missing_field", put("deny_miss.json", mut(lambda d: d["params"].pop("sunset")))),
 ("bad_type", put("deny_bool_week.json", mut(lambda d: d["events"][0].update(week=True)))),
 ("bad_type", put("deny_int_sunset.json", mut(lambda d: d["params"].update(sunset=1)))),
 ("bad_type", put("deny_float_week.json", raw=txt.replace('"week": 0', '"week": 0.5', 1).encode())),
 ("bad_id", put("deny_bad_rule_id.json", mut(lambda d: d["events"][0].update(rule="A1")))),
 ("bad_id", put("deny_caretaker_label.json", mut(lambda d: d["events"][0].update(caretaker="c1")))),
 ("bad_rational", put("deny_unicode_digit.json", mut(lambda d: d["params"].update(dead_threshold="\u0661/3")))),
 ("empty_input", put("deny_empty.json", mut(lambda d: d.update(events=[])))),
 ("count_cap", put("deny_weeks53.json", doc([ev(0, "add", "z1", "C1"), ev(52, "cite", "z1", "C1")]))),
 ("grid_too_large", None),
 ("duplicate_id", put("deny_registry_dup.json", mut(lambda d: d["params"].update(caretakers=["C1", "C1", "C2"])))),
 ("unknown_caretaker", put("deny_unknown_caretaker.json", mut(lambda d: d["params"].update(caretakers=["C1", "C2"])))),
 ("bad_enum", put("deny_bad_kind.json", mut(lambda d: d["events"][1].update(kind="delete")))),
 ("bad_enum", put("deny_bad_sunset.json", mut(lambda d: d["params"].update(sunset="yes")))),
 ("bad_on_unmeasured", put("deny_onu.json", mut(lambda d: d["params"].update(on_unmeasured="HEALTHY")))),
 ("bad_on_expiry", put("deny_on_expiry.json", mut(lambda d: d["params"].update(on_expiry="HEALTHY")))),
 ("week_order", put("deny_week_order.json", mut(lambda d: d["events"].insert(0, d["events"].pop(3))))),
 ("domain_error", put("deny_retire_inactive.json", mut(lambda d: d["events"].append(ev(5, "retire", "a2", "C2"))))),
 ("grid_too_large", put("deny_asof41_grid.json", doc([ev(0, "add", f"r{i}", "C1") for i in range(25)], as_of=41))),
 ("count_cap", put("deny_asof53_weeks.json", doc([ev(0, "add", f"d{i}", "C2") for i in range(8)], as_of=53))),
 ("id_reused", put("deny_id_reused.json", doc([ev(0, "add", "x", "C1"), ev(1, "retire", "x", "C1"), ev(2, "add", "x", "C1"), ev(3, "cite", "x", "C1")] + [ev(w, "cite", "x", "C1") for w in (4, 5)]))),
 ("domain_error", put("deny_dual_add_active_and_id_reused.json", doc([ev(0, "add", "x", "C1"), ev(1, "add", "x", "C1"), ev(2, "retire", "x", "C1"), ev(3, "add", "x", "C1")]))),
 ("week_order", put("deny_dual_week_order_and_add_active.json", mut(lambda d: d["events"].insert(0, ev(3, "add", "a1", "C1"))))),
 ("duplicate_id", put("deny_dual_registry_dup_and_unknown_caretaker.json", mut(lambda d: d["params"].update(caretakers=["C1", "C1"])))),
 ("unknown_caretaker", put("deny_dual_unknown_caretaker_and_bad_kind.json", mut(lambda d: (d["params"].update(caretakers=["C1", "C2"]), d["events"][4].update(kind="delete"))))),
 ("unknown_key", put("deny_dual_unk_and_miss.json", mut(lambda d: (d.update(extra="x"), d["params"].pop("sunset"))))),
 ("missing_field", put("deny_dual_miss_and_type.json", mut(lambda d: (d["events"][0].pop("rule"), d["events"][1].update(week=True))))),
]
# grid over: 25 weeks x 41 rules = 1025 = cap+1
ge = [ev(0, "add", f"g{k:02d}", "C1") for k in range(41)] + [ev(24, "cite", "g00", "C1")]
cases[cases.index(("grid_too_large", None))] = ("grid_too_large", put("deny_grid_1025.json", doc(ge)))
say("== DENY map: expected -> got | exit | stdout bytes | stderr lines | fixture")
ok = True
for exp, path in cases:
    r = subprocess.run([sys.executable, "-B", os.path.join(H, "proto.py")] + ([path] if path else []), capture_output=True, text=True)
    got = r.stderr.split(":")[0].replace("DENY ", "") if r.stderr else "-"
    ok &= got == exp and r.returncode == 2 and r.stdout == "" and len(r.stderr.splitlines()) == 1
    say(f"   {exp:20s} -> {got:20s} | {r.returncode} | {len(r.stdout)} | {len(r.stderr.splitlines())} | {os.path.basename(path) if path else '(no args)'}")
with tempfile.TemporaryDirectory(dir=OUTD) as td:
    reg = os.path.join(td, "r.json"); open(reg, "w").write(txt); os.symlink(reg, os.path.join(td, "l.json")); os.mkfifo(os.path.join(td, "f.json"))
    for nm in ("l.json", "f.json"):
        rc, so, se = cli(os.path.join(td, nm)); ok &= rc == 2 and se.startswith("DENY not_regular_file") and so == ""
        say(f"   not_regular_file ({nm}) -> exit {rc} {se.strip()}")
saved = P.BIT_BUDGET; P.BIT_BUDGET = 0; bb = None
try: P.run(P.validate(json.loads(txt)))
except P.Deny as e: bb = e.code
P.BIT_BUDGET = saved; ok &= bb == "bit_budget_exceeded"
say(f"   bit_budget_exceeded (BIT_BUDGET lowered to 0) -> {bb}")
codes = sorted(set(c for c, _ in cases) | {"not_regular_file", "bit_budget_exceeded"})
say(f"DENY codes exercised ({len(codes)}): {' '.join(codes)}")
say(f"DENY map all as expected: {ok}")

# caps: exactly one mutant per cap (cap accepted, cap+1 DENY)
def many_events(n):
    e = [ev(0, "add", "z1", "C1")] + [ev(0, "cite", "z1", "C1") for _ in range(n - 1)]
    return doc(e)
def weeks_doc(W, nrules):
    e = [ev(0, "add", f"g{k:02d}", "C1") for k in range(nrules)] + [ev(W - 1, "cite", "g00", "C1")]
    return doc(e)
def pad(d, size):
    b = json.dumps(d).encode(); return b + b" " * (size - len(b))
CAPS = [
 ("bytes", "65536", put("cap_bytes_at.json", raw=pad(good, 65536)), "65537", put("cap_bytes_over.json", raw=pad(good, 65537)), "input_too_large"),
 ("depth", "3", put("cap_depth_at.json", good), "4", put("cap_depth_over.json", raw=txt.replace('"events": [', '"events": [[[]],', 1).encode()), "too_deep"),
 ("events", "512", put("cap_events_at.json", many_events(512)), "513", put("cap_events_over.json", many_events(513)), "count_cap"),
 ("weeks", "52", put("cap_weeks_at.json", weeks_doc(52, 1)), "53", put("cap_weeks_over.json", weeks_doc(53, 1)), "count_cap"),
 ("rules", "64", put("cap_rules_at.json", weeks_doc(1, 64)), "65", put("cap_rules_over.json", weeks_doc(1, 65)), "count_cap"),
 ("caretakers (registry)", "3", put("cap_caretakers_at.json", good), "4", put("cap_caretakers_over.json", mut(lambda d: d["params"].update(caretakers=["C1", "C2", "C3", "C4"]))), "count_cap"),
 ("grid weeks x rules", "16x64=1024", put("cap_grid_at.json", weeks_doc(16, 64)), "25x41=1025 (cap+1)", os.path.join(FX, "deny_grid_1025.json"), "grid_too_large"),
 ("int digits", "9999", put("cap_int_at.json", mut(lambda d: d["params"].update(expiry_week=9999))), "10000", put("cap_int_over.json", raw=txt.replace('"expiry_week": 60', '"expiry_week": 10000').encode()), "bad_number"),
 ("rational part", "999", put("cap_rat_at.json", mut(lambda d: d["params"].update(dead_threshold="999/999"))), "1000", put("cap_rat_over.json", mut(lambda d: d["params"].update(dead_threshold="1000/999"))), "bad_rational"),
 ("id length", "32", put("cap_id_at.json", mut(lambda d: [e.update(rule="r" * 32) for e in d["events"] if e["rule"] == "a1"])), "33", put("cap_id_over.json", mut(lambda d: [e.update(rule="r" * 33) for e in d["events"] if e["rule"] == "a1"])), "bad_id"),
]
say("== cap fixtures: at cap -> accepted (exit 0/1); the one cap+1 mutant -> DENY")
UNDER = {"grid weeks x rules": ("33x31=1023", put("cap_grid_under.json", weeks_doc(33, 31)))}
capok = True
for name, at, pa, ov, po, code in CAPS:
    ra = cli(pa); ro = cli(po)
    ga = ra[1].split()[0] if ra[1] else ra[2].strip(); go = ro[2].split(":")[0].replace("DENY ", "") if ro[2] else ro[1].split()[0]
    g = ra[0] in (0, 1) and ro[0] == 2 and go == code; capok &= g
    say(f"   {name:22s} at={at:10s} -> exit {ra[0]} {ga:8s} | over={ov} -> exit {ro[0]} {go} | {os.path.basename(pa)} / {os.path.basename(po)} | ok={g}")
r = cli(put("cap_rat_den_over.json", mut(lambda d: d["params"].update(dead_threshold="1/1000"))))
capok &= r[0] == 2 and r[2].startswith("DENY bad_rational")
for name, (u, pu) in UNDER.items():
    ru = cli(pu); gu = ru[1].split()[0] if ru[1] else ru[2].strip(); g = ru[0] in (0, 1); capok &= g
    say(f"   {name:22s} cap-1={u} -> exit {ru[0]} {gu} | {os.path.basename(pu)} | ok={g}")
say(f"   rational denominator 1/1000 -> exit {r[0]} {r[2].strip()} | ok={r[0] == 2 and r[2].startswith('DENY bad_rational')}")
say(f"cap table all as expected: {capok}")

# bit corners
say("== bit growth (enforcement off): max bits over dead shares (dead/active, active <= 64)")
worst = 0
for nm, d in (("16 rules, 52 weeks", weeks_doc(52, 16)), ("s2", S["s2_growth_no_sunset"])):
    m = P.validate(json.loads(json.dumps(d))); P.STATS["max_bits"] = 0; P.BIT_BUDGET = 10**6; P.run(m); P.BIT_BUDGET = saved
    worst = max(worst, P.STATS["max_bits"]); say(f"   corner {nm}: max_bits={P.STATS['max_bits']}")
say(f"   analytic bound: every chk'd value is a dead share dead/active in lowest terms with active <= 64, so <= {64 .bit_length()} bits (64 itself is 7 bits)")
say(f"   measured worst case = {worst} bits; BIT_BUDGET = {P.BIT_BUDGET}; equal to analytic bound: {P.BIT_BUDGET == 64 .bit_length()}; measured <= budget: {worst <= P.BIT_BUDGET}")
open(os.path.join(OUTD, "check.out"), "w").write("\n".join(out) + "\n")
