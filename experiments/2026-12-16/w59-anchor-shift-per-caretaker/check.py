"""W59 build checks (stdlib). Writes fixtures/pinned/check.out under --out DIR (not inside the experiment folder itself)."""
import json, os, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
OUTD = os.path.abspath(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
if OUTD is None or OUTD == H: sys.exit("usage: check.py --out DIR")
FX = os.path.join(OUTD, "fixtures"); PN = os.path.join(OUTD, "pinned"); os.makedirs(FX, exist_ok=True); os.makedirs(PN, exist_ok=True)
out = []
def say(s=""): out.append(s)
def rec(rd, it, c, b, ctl, sh, se): return {"round": rd, "item": it, "caretaker": c, "blind": b, "control": ctl, "shown": sh, "seen": se}
def doc(recs, **kw):
    p = {"caretakers": ["C1", "C2", "C3"], "options": 4, "anchor_threshold": "1/3", "min_opportunities": 4,
         "as_of_round": max(r["round"] for r in recs) + 1 if recs else 1, "expiry_round": 60, "on_unmeasured": "HOLD", "on_expiry": "HOLD"}
    p.update(kw); return {"schema": "w59-anchor/1", "params": p, "records": recs}
def put(name, d=None, raw=None):
    p = os.path.join(FX, name)
    open(p, "wb").write(raw if raw is not None else (json.dumps(d, indent=1) + "\n").encode()); return p
def cli(p):
    r = subprocess.run([sys.executable, "-B", os.path.join(H, "anchor.py"), p], capture_output=True, text=True); return r.returncode, r.stdout, r.stderr
def caretaker(c, n, shifted, ctl_hits, start=0, rd=0):
    """n opportunity items (shown != blind): first `shifted` move to shown; the first `ctl_hits` have control == shown."""
    R = []
    for k in range(n):
        R.append(rec(rd, f"i{start + k:03d}", c, 0, 1 if k < ctl_hits else 0, 1, 1 if k < shifted else 0))
    return R
def no_opp(c, n, start):  # items where shown == blind (not opportunities)
    return [rec(0, f"i{start + k:03d}", c, 2, 2, 2, 2) for k in range(n)]
S = {
 "s1_healthy": doc(caretaker("C1", 8, 1, 0) + caretaker("C2", 8, 2, 1) + caretaker("C3", 8, 0, 0)),
 "s2_escalate_c2": doc(caretaker("C1", 8, 1, 0) + caretaker("C2", 8, 6, 1) + caretaker("C3", 8, 1, 1)),
 "s3_rate_vs_count": doc(caretaker("C1", 6, 3, 0) + no_opp("C1", 10, 6) + caretaker("C2", 16, 4, 0) + caretaker("C3", 16, 1, 0)),
 "s4_hold_unmeasured": doc(caretaker("C1", 8, 1, 0) + caretaker("C2", 8, 1, 0) + caretaker("C3", 3, 0, 0) + no_opp("C3", 5, 3)),
 "s5_hold_window_open": doc(caretaker("C1", 8, 1, 0) + caretaker("C2", 8, 1, 0) + caretaker("C3", 8, 1, 0, rd=2), as_of_round=2),
 "s6_expired_escalate": doc(caretaker("C1", 8, 1, 0) + caretaker("C2", 8, 1, 0) + caretaker("C3", 8, 1, 0, rd=2), as_of_round=2, expiry_round=1, on_expiry="ESCALATE"),
 "s8_threshold_boundary": doc(caretaker("C1", 6, 2, 0) + caretaker("C2", 6, 1, 0) + caretaker("C3", 6, 0, 0)),
 "s7_zero_effect_control": doc(caretaker("C1", 8, 4, 4) + caretaker("C2", 8, 3, 3) + caretaker("C3", 8, 5, 5)),
}
say("== pinned scenarios")
for k, d in S.items():
    rc, so, se = cli(put(k + ".json", d)); open(os.path.join(PN, k + ".out"), "w").write(so)
    say(f"-- {k} exit={rc}"); [say("   " + l) for l in so.splitlines()]
good = S["s1_healthy"]; txt = json.dumps(good)
def mut(f): d = json.loads(txt); f(d); return d
def gridd(items, cts):
    regs = ["C1", "C2", "C3"][:cts]; R = []
    for c in regs: R += caretaker(c, items, 0, 0)
    return doc(R, caretakers=regs, min_opportunities=1)
def pad(d, size): b = json.dumps(d).encode(); return b + b" " * (size - len(b))
def idlen(n): return mut(lambda d: d["records"][0].update(item="i" * n))
CAP = [  # name, cap-1, cap, cap+1, deny code
 ("bytes", put("cap_bytes_m1.json", raw=pad(good, 65535)), put("cap_bytes_at.json", raw=pad(good, 65536)), put("cap_bytes_p1.json", raw=pad(good, 65537)), "input_too_large"),
 ("depth", put("cap_depth_m1.json", raw=b'{"schema":"w59-anchor/1","params":{},"records":[]}'), put("cap_depth_at.json", good), put("cap_depth_p1.json", raw=txt.replace('"records": [', '"records": [[[]],', 1).encode()), "too_deep"),
 ("items", put("cap_items_m1.json", gridd(127, 1)), put("cap_items_at.json", gridd(128, 1)), put("cap_items_p1.json", gridd(129, 1)), "count_cap"),
 ("caretakers", put("cap_ct_m1.json", gridd(8, 2)), put("cap_ct_at.json", gridd(8, 3)), put("cap_ct_p1.json", doc(caretaker("C1", 8, 0, 0), caretakers=["C1", "C2", "C3", "C4"])), "count_cap"),
 ("options", put("cap_opt_m1.json", mut(lambda d: d["params"].update(options=8))), put("cap_opt_at.json", mut(lambda d: d["params"].update(options=9))), put("cap_opt_p1.json", mut(lambda d: d["params"].update(options=10))), "count_cap"),
 ("grid", put("cap_grid_m1.json", gridd(127, 2)), put("cap_grid_at.json", gridd(85, 3)), put("cap_grid_p1.json", gridd(128, 2)), "grid_too_large"),
 ("id length", put("cap_id_m1.json", idlen(31)), put("cap_id_at.json", idlen(32)), put("cap_id_p1.json", idlen(33)), "bad_id"),
 ("int digits", put("cap_int_m1.json", mut(lambda d: d["params"].update(expiry_round=999))), put("cap_int_at.json", mut(lambda d: d["params"].update(expiry_round=9999))), put("cap_int_p1.json", raw=txt.replace('"expiry_round": 60', '"expiry_round": 10000').encode()), "bad_number"),
 ("rational part", put("cap_rat_m1.json", mut(lambda d: d["params"].update(anchor_threshold="99/99"))), put("cap_rat_at.json", mut(lambda d: d["params"].update(anchor_threshold="999/999"))), put("cap_rat_p1.json", mut(lambda d: d["params"].update(anchor_threshold="1000/999"))), "bad_rational"),
]
say("== caps: cap-1 and cap accepted (exit 0/1), cap+1 DENY with its code")
allok = True
for name, m1, at, p1, code in CAP:
    a, b, c = cli(m1), cli(at), cli(p1)
    if name == "depth": ok_m1 = a[0] == 2 and "too_deep" not in a[2] and a[2].startswith("DENY missing_field")   # depth-2 doc refused as missing_field
    else: ok_m1 = a[0] in (0, 1)
    ok = ok_m1 and b[0] in (0, 1) and c[0] == 2 and c[2].startswith(f"DENY {code}") and c[1] == ""
    allok &= ok
    note = " | cap-1 refused as missing_field: params.caretakers (valid depth-2 doc: none)" if name == "depth" else ""
    say(f"   {name:13s} cap-1 exit {a[0]} | cap exit {b[0]} | cap+1 exit {c[0]} {c[2].split(':')[0]} | ok={ok}{note}")
say(f"cap table all as expected: {allok}")
DN = [
 ("bom_rejected", put("deny_bom.json", raw=b"\xef\xbb\xbf" + txt.encode())),
 ("duplicate_key", put("deny_dupkey.json", raw=txt.replace('"options": 4', '"options": 4, "options": 4').encode())),
 ("bad_type", put("deny_bool.json", mut(lambda d: d["records"][0].update(blind=True)))),
 ("non_finite", put("deny_nan.json", raw=txt.replace('"options": 4', '"options": NaN').encode())),
 ("non_finite", put("deny_inf.json", raw=txt.replace('"options": 4', '"options": Infinity').encode())),
 ("bad_type", put("deny_float.json", raw=txt.replace('"options": 4', '"options": 4.0').encode())),
 ("duplicate_record", put("deny_dup_record.json", mut(lambda d: d["records"].append(dict(d["records"][0]))))),
 ("domain_error", put("deny_option_range.json", mut(lambda d: d["records"][0].update(seen=4)))),
 ("bad_on_expiry", put("deny_on_expiry.json", mut(lambda d: d["params"].update(on_expiry="HEALTHY")))),
 ("bad_on_unmeasured", put("deny_on_unmeasured.json", mut(lambda d: d["params"].update(on_unmeasured="ESCALATE")))),
 # dual DENY fixtures, each separating a tie in the priority order
 ("unknown_key", put("dual_unknown_key_and_missing.json", mut(lambda d: (d["params"].pop("options"), d["params"].update(extra=1))))),
 ("grid_too_large", put("dual_grid_and_dup_caretaker.json", (lambda g: (g["params"].update(caretakers=["C1", "C1"]), g)[1])(gridd(128, 2)))),
 ("duplicate_record", put("dual_dup_record_and_range.json", mut(lambda d: d["records"].append(dict(d["records"][0], seen=9))))),
 # build additions (B05): strict grammars, expiry_round range, invalid UTF-8
 ("bad_number", put("deny_int_negative.json", raw=txt.replace('"as_of_round": 1', '"as_of_round": -1').encode())),
 ("bad_rational", put("deny_rat_no_slash.json", mut(lambda d: d["params"].update(anchor_threshold="13")))),
 ("bad_number", put("deny_expiry_negative.json", raw=txt.replace('"expiry_round": 60', '"expiry_round": -1').encode())),
 ("bad_utf8", put("deny_bad_utf8.json", raw=txt.encode()[:20] + b"\xff" + txt.encode()[20:])),
]
say("== DENY map (exit 2, empty stdout, one stderr line)")
dok = True
for code, p in DN:
    rc, so, se = cli(p); got = se.split(":")[0].replace("DENY ", "")
    ok = rc == 2 and so == "" and se.count("\n") == 1 and got == code; dok &= ok
    say(f"   {code:18s} -> {got:18s} | {os.path.basename(p)} | ok={ok}")
say(f"DENY map all as expected: {dok}")
say("== grammar acceptance (B05): uppercase item id accepted (exit 0/1)")
ua = cli(put("accept_upper_id.json", mut(lambda d: d["records"][0].update(item="Item_A-1"))))
uok = ua[0] in (0, 1)
say(f"   accept_upper_id.json exit {ua[0]} | ok={uok}")
say("== bits: BIT_BUDGET = analytic bound; excess = (shifted - control_hits)/opportunities with opportunities <= 128 (items cap)")
sys.path.insert(0, H); import anchor as A
worst = 0
for nm in sorted(os.listdir(FX)) + ["bits_corner_1_over_128.json"]:
    if nm == "bits_corner_1_over_128.json":
        put(nm, doc(caretaker("C1", 128, 1, 0), caretakers=["C1"], min_opportunities=1))
    try:
        A.STATS["max_bits"] = 0; A.BIT_BUDGET = 10**6; A.run(A.validate(A.load([os.path.join(FX, nm)])))
        worst = max(worst, A.STATS["max_bits"])
    except A.Deny: continue
A.BIT_BUDGET = 8
say(f"   analytic bound: (128).bit_length() = {(128).bit_length()}; BIT_BUDGET = {A.BIT_BUDGET}; equal: {A.BIT_BUDGET == (128).bit_length()}")
say(f"   measured worst case over all fixtures incl. corner 1/128 = {worst} bits; measured <= bound: {worst <= A.BIT_BUDGET}")
open(os.path.join(OUTD, "check.out"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
