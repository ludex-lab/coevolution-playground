"""W60 v5 checks for twostage_v5.py (stdlib). Writes fixtures_v5/, pinned_v5/ and check_v5.out under --out DIR.
--out must be a new empty folder (realpath) and must not be work/, inside it, or above it.
fixtures_v5 = byte copies of the 93 fixtures_v4 files plus:
  FIX-R4-1(a) F51 counterexamples f51a_mixed_corner (two hypotheses, H-A window 4..5 working [91/100,92/100];
  H-B window 5..5 working [64/100,65/100]) and f51b_nonmonotone (window 2..3, working [14/100,86/100]), built as in
  checker/r4_04_interval_interior.py;
  FIX-R4-1(a) point versions of the mixed corner and of the non-monotone interior point, and a point-interval-syntax
  variant that is an interval on one field only."""
import copy, json, os, shutil, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
def usage(msg):
    sys.stderr.write(f"usage: check_v5.py --out DIR ({msg})\n"); sys.exit(2)
args = sys.argv[1:]
if args.count("--out") != 1: usage("--out is required exactly once")
i = args.index("--out")
if i + 1 >= len(args) or len(args) != 2: usage("--out needs one value and no other arguments")
OUTD = os.path.realpath(args[i + 1])
if OUTD == H or OUTD.startswith(H + os.sep) or H.startswith(OUTD + os.sep) or OUTD == os.path.dirname(H): usage("--out must not be work/, inside it, or above it")
if os.path.exists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)): usage("--out must be a new empty folder")
PY = [sys.executable, "-I", "-B"]
TOOL = os.path.join(H, "twostage_v5.py"); TOOL4 = os.path.join(H, "twostage_v4.py")
def run(tool, path):
    r = subprocess.run(PY + [tool, path], capture_output=True)
    return r.returncode, r.stdout, r.stderr
def first(r):
    t = (r[1] or r[2]).decode(errors="replace").splitlines()
    return t[0] if t else ""
def dump(d): return json.dumps(d, indent=1).encode()
def hyp(i, lo, hi, x, y):
    iv = f"[{x},{y}]"; ivh = None
    return {"id": i, "units": 5, "lo": lo, "hi": hi, "working": {"pilot": iv, "main": iv}, "half": {"pilot": iv, "main": iv},
            "chance": {"pilot": "1/4", "main": iv}}
def shift(q):
    from fractions import Fraction as F
    v = F(q) + F(1, 20); return f"{v.numerator}/{v.denominator}"
def hyp_iv(i, lo, hi, x, y):
    h = hyp(i, lo, hi, x, y); h["half"]["main"] = f"[{shift(x)},{shift(y)}]"; return h
def hyp_pt(i, lo, hi, x):
    h = {"id": i, "units": 5, "lo": lo, "hi": hi, "working": {"pilot": x, "main": x}, "half": {"pilot": x, "main": shift(x)},
         "chance": {"pilot": "1/4", "main": x}}
    return h
def main():
    os.makedirs(OUTD, exist_ok=True)
    fx = os.path.join(OUTD, "fixtures_v5"); pn = os.path.join(OUTD, "pinned_v5")
    os.makedirs(fx); os.makedirs(pn)
    src4 = os.path.join(H, "fixtures_v4")
    for f in sorted(os.listdir(src4)): shutil.copyfile(os.path.join(src4, f), os.path.join(fx, f))
    base = json.load(open(os.path.join(src4, "iv1_point_as_interval.json")))
    def doc(hyps):
        d = copy.deepcopy(base); d["params"].update({"pilot_size": 100, "reps": 100, "tol": "1/20"}); d["hypotheses"] = hyps; return d
    one_field = doc([hyp_pt("T", 4, 5, "9/10")]); one_field["hypotheses"][0]["chance"]["main"] = "[9/10,9/10]"
    NEW = {
        "f51a_mixed_corner": (doc([hyp_iv("A", 4, 5, "91/100", "92/100"), hyp_iv("B", 5, 5, "64/100", "65/100")]),
                              "DENY interval_unsupported: hypotheses[0].working.pilot", "F51 (a) mixed corner: v4 gave HEALTHY"),
        "f51b_nonmonotone": (doc([hyp_iv("T", 2, 3, "14/100", "86/100")]),
                             "DENY interval_unsupported: hypotheses[0].working.pilot", "F51 (b) non-monotone window 2..3: v4 gave HEALTHY"),
        "f51c_mixed_corner_point": (doc([hyp_pt("A", 4, 5, "91/100"), hyp_pt("B", 5, 5, "65/100")]), None,
                                    "mixed corner (A lo, B hi) written as points: point path, same as v4"),
        "f51d_nonmonotone_interior_point": (doc([hyp_pt("T", 2, 3, "1/2")]), None,
                                            "interior point 1/2 of f51b written as a point: point path, same as v4"),
        "f51e_one_field_interval": (one_field, "DENY interval_unsupported: hypotheses[0].chance.main",
                                    "point design with one field [9/10,9/10]: any interval input is refused"),
    }
    out = ["== W60 v5 two-stage checks (python3 -I -B, stdlib)", f"== fixtures_v5: {len(os.listdir(src4))} byte copies of fixtures_v4"]
    names4 = sorted(os.listdir(src4)); ivn = [f for f in names4 if f.startswith("iv")]
    same = [f for f in names4 if f not in ivn and run(TOOL, os.path.join(fx, f)) == run(TOOL4, os.path.join(src4, f))]
    noniv = [f for f in names4 if f not in ivn]
    ok_all = len(same) == len(noniv)
    out.append(f"== v4 parity on non-interval fixtures: twostage_v5.py and twostage_v4.py agree (exit, stdout, stderr) on {len(same)}/{len(noniv)}")
    out.append(f"== v4 interval fixtures (iv1..iv8): v5 must give DENY interval_unsupported ({len(ivn)} files)")
    for f in ivn:
        r = run(TOOL, os.path.join(fx, f)); r4 = run(TOOL4, os.path.join(src4, f)); got = first(r)
        ok = got.startswith("DENY interval_unsupported: ") and r[0] == 2 and r[1] == b"" and r[2].count(b"\n") == 1 and b"Traceback" not in r[2]
        ok_all = ok_all and ok
        out.append(f"   {f[:-5]:36s} v4: {first(r4)} | v5: exit {r[0]} {got} | ok={ok}")
    out.append("== FIX-R4-1(a) F51 fixtures and point controls")
    for name in sorted(NEW):
        d, want, note = NEW[name]
        p = os.path.join(fx, name + ".json"); open(p, "wb").write(dump(d))
        r = run(TOOL, p); r4 = run(TOOL4, p); got = first(r); tb = b"Traceback" in r[2]
        if want is None:
            ok = r == r4 and not tb
            if name == "f51c_mixed_corner_point" or name == "f51d_nonmonotone_interior_point": ok = ok and got.startswith("ESCALATE")
        else:
            ok = got == want and not tb and r[0] == 2 and r[1] == b"" and r[2].count(b"\n") == 1
        ok_all = ok_all and ok
        out.append(f"   {name:36s} {note}: v4: exit {r4[0]} {first(r4)} | v5: exit {r[0]} {got} | traceback={tb} | ok={ok}")
    # pinned: every static fixture plus the special inputs are not pinned; pin stdout of accepted and stderr of denied runs
    for f in sorted(os.listdir(fx)):
        r = run(TOOL, os.path.join(fx, f)); n = f[:-5]
        if r[0] == 2: open(os.path.join(pn, n + ".err"), "wb").write(r[2])
        else: open(os.path.join(pn, n + ".out"), "wb").write(r[1])
    out.append(f"fixtures_v5 total: {len(os.listdir(fx))}; pinned_v5 files: {len(os.listdir(pn))}")
    out.append(f"all v5 checks ok: {ok_all}")
    open(os.path.join(OUTD, "check_v5.out"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
main()
