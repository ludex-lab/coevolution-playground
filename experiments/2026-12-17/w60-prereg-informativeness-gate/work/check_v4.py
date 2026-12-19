"""W60 v4 checks for twostage_v4.py (stdlib). Writes fixtures_v4/, pinned_v4/ and check_v4.out under --out DIR.
--out must be a new empty folder (realpath) and must not be work/, inside it, or above it.
fixtures_v4 = byte copies of the 76 fixtures_v3 files plus the v4 fixtures:
  FIX-R3-1 single-clause fixtures c1..c5 (one B22 clause broken each, base design otherwise) and c6 (half null + chance.pilot break);
  FIX-R3-5 null fixtures n1 (working null), n2 (chance null), n3 (both null);
  FIX-R3-4 interval fixtures iv1..iv8."""
import copy, hashlib, json, os, shutil, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
def usage(msg):
    sys.stderr.write(f"usage: check_v4.py --out DIR ({msg})\n"); sys.exit(2)
args = sys.argv[1:]
if args.count("--out") != 1: usage("--out is required exactly once")
i = args.index("--out")
if i + 1 >= len(args) or len(args) != 2: usage("--out needs one value and no other arguments")
OUTD = os.path.realpath(args[i + 1])
if OUTD == H or OUTD.startswith(H + os.sep) or H.startswith(OUTD + os.sep) or OUTD == os.path.dirname(H): usage("--out must not be work/, inside it, or above it")
if os.path.exists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)): usage("--out must be a new empty folder")
PY = [sys.executable, "-I", "-B"]
TOOL = os.path.join(H, "twostage_v4.py"); TOOL3 = os.path.join(H, "twostage_v3.py")
def run(tool, path):
    r = subprocess.run(PY + [tool, path], capture_output=True)
    return r.returncode, r.stdout, r.stderr
def first(r):
    t = (r[1] or r[2]).decode(errors="replace").splitlines()
    return t[0] if t else ""
def dump(d): return json.dumps(d, indent=1).encode()
BASE = json.load(open(os.path.join(H, "fixtures_v3", "v2s02_healthy_small.json")))
def mk(f):
    d = copy.deepcopy(BASE); f(d["hypotheses"][0]); return d
def s(h, k, p=None, m=None):
    if p is not None: h[k]["pilot"] = p
    if m is not None: h[k]["main"] = m
NEW = {
    # FIX-R3-1: exactly one clause broken each
    "c1_working_pilot_ne_main": (mk(lambda h: (s(h, "working", p="17/20"), s(h, "half", p="17/20"))), "DENY scenario_mismatch: T", "B1 working.pilot = working.main broken only (working.pilot 17/20, half.pilot 17/20)"),
    "c2_half_pilot_ne_working_pilot": (mk(lambda h: s(h, "half", p="17/20")), "DENY scenario_mismatch: T", "B4 half.pilot = working.pilot broken only (half.pilot 17/20)"),
    "c3_chance_main_ne_working_main": (mk(lambda h: s(h, "chance", m="17/20")), "DENY scenario_mismatch: T", "B2 chance.main = working.main broken only (chance.main 17/20)"),
    "c4_half_main_ne_working_plus_delta": (mk(lambda h: s(h, "half", m="9/10")), "DENY scenario_mismatch: T", "B5 half.main = working.main + 1/20 broken only (half.main 9/10)"),
    "c5_chance_pilot_ne_quarter": (mk(lambda h: s(h, "chance", p="1/5")), "DENY scenario_mismatch: T", "B3 chance.pilot = 1/4 broken only (chance.pilot 1/5)"),
    "c6_half_null_chance_pilot_break": (mk(lambda h: (h.__setitem__("half", None), s(h, "chance", p="1/5"))), "DENY scenario_mismatch: T", "B9 half null, chance.pilot 1/5: the chance clause must still be checked"),
    # FIX-R3-5
    "n1_working_null": (mk(lambda h: h.__setitem__("working", None)), "DENY scenario_mismatch: T", "working null"),
    "n2_chance_null": (mk(lambda h: h.__setitem__("chance", None)), "DENY scenario_mismatch: T", "chance null"),
    "n3_working_and_chance_null": (mk(lambda h: (h.__setitem__("working", None), h.__setitem__("chance", None)))),
}
NEW["n3_working_and_chance_null"] = (NEW["n3_working_and_chance_null"], "DENY scenario_mismatch: T", "working and chance null")
def iv_all(h):
    for k in ("working", "half", "chance"):
        for e in ("pilot", "main"): h[k][e] = "[" + h[k][e] + "," + h[k][e] + "]"
def iv_wide(h):
    s(h, "working", "[9/10,19/20]", "[9/10,19/20]"); s(h, "half", "[9/10,19/20]", "[19/20,1]"); s(h, "chance", None, "[9/10,19/20]")
IV = {
    "iv1_point_as_interval": (mk(iv_all), "HEALTHY informative", "every rate written as [x,x]: same verdict as the point base"),
    "iv2_wide_unstable": (mk(iv_wide), "ESCALATE rounding_unstable", "working [9/10,19/20] etc.: low end HEALTHY, high end refuse_uninformative"),
    "iv3_high_end_half_break": (mk(lambda h: (iv_wide(h), s(h, "half", None, "[19/20,19/20]"))), "DENY scenario_mismatch: T", "half.main high end 19/20 instead of 1: only the high end breaks"),
    "iv4_low_end_working_break": (mk(lambda h: (iv_wide(h), s(h, "working", "[17/20,19/20]", None))), "DENY scenario_mismatch: T", "working.pilot low end 17/20: only the low end breaks"),
    "iv5_reversed": (mk(lambda h: s(h, "working", "[19/20,9/10]")), "DENY domain_error: T", "interval with lo > hi"),
    "iv6_chance_pilot_interval": (mk(lambda h: (iv_wide(h), s(h, "chance", "[1/5,1/4]", None))), "DENY scenario_mismatch: T", "chance.pilot [1/5,1/4] is not the point 1/4 at both ends"),
    "iv7_half_not_shifted": (mk(lambda h: (iv_wide(h), s(h, "half", None, "[9/10,19/20]"))), "DENY scenario_mismatch: T", "half.main = working.main, not working.main + 1/20, at both ends"),
    "iv8_bad_syntax": (mk(lambda h: s(h, "working", "[9/10;19/20]")), "DENY bad_rational: hypotheses[0].working.pilot", "malformed interval"),
}
def main():
    os.makedirs(OUTD, exist_ok=True)
    fx = os.path.join(OUTD, "fixtures_v4"); pn = os.path.join(OUTD, "pinned_v4")
    os.makedirs(fx); os.makedirs(pn)
    src3 = os.path.join(H, "fixtures_v3")
    for f in sorted(os.listdir(src3)): shutil.copyfile(os.path.join(src3, f), os.path.join(fx, f))
    out = ["== W60 v4 two-stage checks (python3 -I -B, stdlib)",
           f"== fixtures_v4: {len(os.listdir(src3))} byte copies of fixtures_v3"]
    # v3 parity
    same = 0; names3 = sorted(os.listdir(src3))
    for f in names3:
        a = run(TOOL, os.path.join(fx, f)); b = run(TOOL3, os.path.join(src3, f))
        same += a == b
    out.append(f"== v3 parity: twostage_v4.py and twostage_v3.py agree (exit, stdout, stderr) on {same}/{len(names3)} fixtures_v3")
    for n in sorted(os.listdir(os.path.join(H, "pinned_v3"))):
        r = run(TOOL, os.path.join(fx, n[:-4] + ".json"))
        open(os.path.join(pn, n), "wb").write(r[1])
    ok_all = same == len(names3)
    for title, group in (("FIX-R3-1 single-clause fixtures (c1..c6) and FIX-R3-5 null fixtures (n1..n3)", NEW),
                         ("FIX-R3-4 interval fixtures (iv1..iv8)", IV)):
        out.append("== " + title)
        for name in sorted(group):
            d, want, note = group[name]
            p = os.path.join(fx, name + ".json"); open(p, "wb").write(dump(d))
            r = run(TOOL, p); got = first(r)
            tb = b"Traceback" in r[2]
            ok = got == want and not tb and (r[0] == 2) == want.startswith("DENY")
            if want.startswith("DENY"): ok = ok and r[1] == b"" and r[2].count(b"\n") == 1
            ok_all = ok_all and ok
            open(os.path.join(pn, name + (".err" if want.startswith("DENY") else ".out")), "wb").write(r[2] if want.startswith("DENY") else r[1])
            ivl = [l for l in r[1].decode().splitlines() if l.startswith("interval")]
            out.append(f"   {name:36s} {note}: exit {r[0]} {got}{' | ' + ivl[0] if ivl else ''} | traceback={tb} | ok={ok}")
    # interval line content for iv1/iv2
    for name in ("iv1_point_as_interval", "iv2_wide_unstable"):
        r = run(TOOL, os.path.join(fx, name + ".json"))
        out.append(f"   {name} interval line: " + "; ".join(l for l in r[1].decode().splitlines() if l.startswith("interval")))
    out.append(f"fixtures_v4 total: {len(os.listdir(fx))}")
    out.append(f"all v4 checks ok: {ok_all}")
    open(os.path.join(OUTD, "check_v4.out"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
main()
