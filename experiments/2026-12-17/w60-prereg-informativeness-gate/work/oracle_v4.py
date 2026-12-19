"""W60 v4 independent oracle (copy of oracle_v3.py; F45: the docstring run line now names this script) (stdlib, exact Fractions). Written from the PACK spec; imports neither twostage_v3.py, twostage.py nor gate.py.
Binomial coefficients come from Pascal rows (no math.comb).
A: recomputes every two-stage P(HELD) printed in pinned_v3 (and checks the printed status of the rule row).
B: the true unit recovery rates of the W60 H1 toy from the exact noise distribution (sum of 4 uniform ints in [-10, 10]).
C: v1 B12 predictive mean (Checker c08) reproduced, and the exact two-arm Fisher power (float-free) for the Top oracle row.
D: v1 pinned one-stage probabilities re-checked.
Run: python3 -I -B oracle_v4.py --out DIR (reads files next to this script; --out must be new or empty, not work/)."""
import json, os, sys
from fractions import Fraction as F
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
def usage(msg):
    sys.stderr.write(f"usage: oracle_v3.py --out DIR ({msg})\n"); sys.exit(2)
args = sys.argv[1:]
if args.count("--out") != 1: usage("--out is required exactly once")
i = args.index("--out")
if i + 1 >= len(args) or len(args) != 2: usage("--out needs one value and no other arguments")
OUTD = os.path.realpath(args[i + 1])
if OUTD == H or OUTD.startswith(H + os.sep) or H.startswith(OUTD + os.sep): usage("--out must not be work/ or inside it")
if os.path.exists(OUTD) and (not os.path.isdir(OUTD) or os.listdir(OUTD)): usage("--out must be a new or empty folder")

def pascal_row(n):
    row = [1]
    for _ in range(n): row = [1] + [row[k] + row[k + 1] for k in range(len(row) - 1)] + [1]
    return row
def binom_window(n, lo, hi, p):
    row = pascal_row(n)
    return sum(row[j] * p ** j * (1 - p) ** (n - j) for j in range(lo, hi + 1))
def binom_pmf(n, p):
    row = pascal_row(n)
    return [row[k] * p ** k * (1 - p) ** (n - k) for k in range(n + 1)]
def ceil_f(x): return -(-x.numerator // x.denominator)
def floor_f(x): return x.numerator // x.denominator
def two_stage_prob(h, m, R, tol, p, q):
    g_main = binom_window(h["units"], h["lo"], h["hi"], q)
    xr = binom_pmf(R, g_main); pc = binom_pmf(m, p); total = F(0)
    for c in range(m + 1):
        gc = binom_window(h["units"], h["lo"], h["hi"], F(c, m))
        lo = max(ceil_f(R * (gc - tol)), 0); hi = min(floor_f(R * (gc + tol)), R)
        total += pc[c] * (sum(xr[x] for x in range(lo, hi + 1)) if lo <= hi else 0)
    return total
def dec(x, d=6):
    s = x * 10 ** d; w = s.numerator // s.denominator
    if (s - w) * 2 >= 1: w += 1
    t = str(w).rjust(d + 1, "0"); return t[:-d] + "." + t[-d:]
def shown(x):
    if x is None: return "n/a"
    return f"{x.numerator}/{x.denominator}~{dec(x)}" if x.denominator.bit_length() < 80 else f"~{dec(x)}"

out = ["== W60 v3 independent oracle (Pascal rows, no math.comb, no import of twostage.py or gate.py)"]
os.makedirs(OUTD, exist_ok=True)
agree = total = 0
for name in sorted(os.listdir(os.path.join(H, "pinned_v3"))):
    d = json.load(open(os.path.join(H, "fixtures_v3", name[:-4] + ".json")))
    lines = open(os.path.join(H, "pinned_v3", name)).read().splitlines()
    m, R, tol = d["params"]["pilot_size"], d["params"]["reps"], F(d["params"]["tol"])
    rule = {k: F(1) for k in ("working", "half", "chance")}
    for h in d["hypotheses"]:
        vals = {}
        for k in ("working", "half", "chance"):
            if h[k] is None: vals[k] = None
            else: vals[k] = two_stage_prob(h, m, R, tol, F(h[k]["pilot"]), F(h[k]["main"]))
            rule[k] = None if (vals[k] is None or rule[k] is None) else rule[k] * vals[k]
        line = next(l for l in lines if l.startswith(f"hyp {h['id']} "))
        for k in ("working", "half", "chance"):
            total += 1; agree += f" {k}={shown(vals[k])} " in line + " "
    line = next(l for l in lines if l.startswith("rule ALL "))
    for k in ("working", "half", "chance"):
        total += 1; agree += f" {k}={shown(rule[k])} " in line + " "
out.append(f"== A: two-stage values agreeing with pinned_v3: {agree}/{total}")

# B: exact noise distribution
cnt = {0: 1}
for _ in range(4):
    nxt = {}
    for s, w in cnt.items():
        for u in range(-10, 11): nxt[s + u] = nxt.get(s + u, 0) + w
    cnt = nxt
Dn = 21 ** 4
def below(t): return F(sum(w for s, w in cnt.items() if s < t), Dn)
def recover(gap):
    tot = F(0)
    for x, w in cnt.items():
        pr = F(w, Dn)
        for e in (0, gap, 2 * gap): pr *= below(3 * gap + x - e)
        tot += pr
    return tot
reg = json.load(open(os.path.join(H, "fixtures_v3", "v2s01_regress_w60_h1.json")))
tf, th = recover(18), recover(9)
ok_rates = (F(reg["hypotheses"][0]["working"]["pilot"]) == tf and F(reg["hypotheses"][1]["working"]["pilot"]) == th
            and F(reg["hypotheses"][0]["half"]["main"]) == tf + F(1, 20) and F(reg["hypotheses"][1]["half"]["main"]) == th + F(1, 20)
            and all(h["chance"]["pilot"] == "1/4" for h in reg["hypotheses"]))
out.append("== B: W60 H1 toy true unit recovery rates (exact noise convolution)")
out.append(f"   full (gap 18) = {tf} ~{dec(tf)}; half (gap 9) = {th} ~{dec(th)}")
out.append(f"   regression fixture uses these rates (working), half main = true + 1/20, chance pilot = 1/4: {ok_rates}")
pw = two_stage_prob(reg["hypotheses"][0], 400, 200, F(1, 20), tf, tf); ph = two_stage_prob(reg["hypotheses"][1], 400, 200, F(1, 20), th, th)
out.append(f"   two-stage P(H1a HELD | working) ~{dec(pw, 6)}; P(H1b HELD | working) ~{dec(ph, 6)}; rule (product) ~{dec(pw * ph, 6)}; rule ~{dec(pw * ph, 2)}")
out.append(f"   Checker c03 (float sum): 0.733069 / 0.635912 / 0.466167; equal at 6 decimals: {(dec(pw), dec(ph), dec(pw * ph)) == ('0.733069', '0.635912', '0.466167')}")

# C: v1 B12 predictive mean and Fisher power
def g5(p): return binom_window(5, 4, 5, p)
out.append("== C: v1 B12 predictive mean (Checker c08) and exact two-arm Fisher power")
for arm, c, obs in (("full", 329, 159), ("half", 258, 64)):
    p = F(c, 400); pt = g5(p)
    pred = sum(w * g5(F(k, 400)) for k, w in enumerate(binom_pmf(400, p)))
    out.append(f"   {arm}: point ~{dec(pt)}; predictive mean ~{dec(pred)}; |point-mean| ~{dec(abs(pt - pred))}; obs {obs}/200; |obs-mean| ~{dec(abs(F(obs, 200) - pred))}")
n = 64; p1, p2 = F(21, 100), F(7, 100); crit = {}
def rejects(a, c):
    K = a + c
    if K not in crit:
        lo, hi = max(0, K - n), min(K, n)
        pr = {x: F(pascal_row(n)[x] * pascal_row(n)[K - x], pascal_row(2 * n)[K]) for x in range(lo, hi + 1)}
        crit[K] = {x: sum(v for v in pr.values() if v <= pr[x]) <= F(1, 20) for x in pr}
    return crit[K][a]
fp = sum(w1 * w2 for a, w1 in enumerate(binom_pmf(n, p1)) for c, w2 in enumerate(binom_pmf(n, p2)) if rejects(a, c))
out.append(f"   exact Fisher two-sided power, 21/100 vs 7/100, 64 per arm, alpha 1/20 = ~{dec(fp, 6)} (~{dec(fp, 4)}); Checker c06: 0.5485")

# D: v1 one-stage pinned values
agree1 = total1 = 0
for name in sorted(os.listdir(os.path.join(H, "pinned"))):
    d = json.load(open(os.path.join(H, "fixtures", name[:-4] + ".json")))
    lines = open(os.path.join(H, "pinned", name)).read().splitlines()
    rule = {k: F(1) for k in ("working", "half", "chance")}
    for h in d["hypotheses"]:
        vals = {k: (None if h[k] is None else binom_window(h["units"], h["lo"], h["hi"], F(h[k]))) for k in ("working", "half", "chance")}
        for k in vals: rule[k] = None if (vals[k] is None or rule[k] is None) else rule[k] * vals[k]
        line = next(l for l in lines if l.startswith(f"hyp {h['id']} "))
        for k in vals:
            s = "n/a" if vals[k] is None else (f"{vals[k].numerator}/{vals[k].denominator}~{dec(vals[k])}" if len(str(vals[k].denominator)) <= 24 else f"~{dec(vals[k])}")
            total1 += 1; agree1 += f" {k}={s} " in line + " "
    line = next(l for l in lines if l.startswith("rule ALL "))
    for k in rule:
        s = "n/a" if rule[k] is None else (f"{rule[k].numerator}/{rule[k].denominator}~{dec(rule[k])}" if len(str(rule[k].denominator)) <= 24 else f"~{dec(rule[k])}")
        total1 += 1; agree1 += f" {k}={s} " in line + " "
out.append(f"== D: v1 one-stage values agreeing with v1 pinned/: {agree1}/{total1}")

# E: FIX-R2-1 structure of every accepted fixtures_v3 input, and the scenario fixtures that must be refused
DELTA, CP = F(1, 20), F(1, 4)
def struct_ok(d):
    for h in d["hypotheses"]:
        w = {s: F(h["working"][s]) for s in ("pilot", "main")}
        if w["pilot"] != w["main"] or F(h["chance"]["main"]) != w["main"] or F(h["chance"]["pilot"]) != CP: return False
        if h["half"] is not None and (F(h["half"]["pilot"]) != w["pilot"] or F(h["half"]["main"]) != w["main"] + DELTA): return False
    return True
acc = bad = skipped = 0
for name in sorted(os.listdir(os.path.join(H, "fixtures_v3"))):
    try: d = json.load(open(os.path.join(H, "fixtures_v3", name), encoding="utf-8-sig"))
    except Exception: continue
    if not isinstance(d, dict) or d.get("schema") != "w60-twostage/1" or not isinstance(d.get("hypotheses"), list) or not d["hypotheses"]: continue
    if not all(isinstance(h, dict) and "working" in h for h in d["hypotheses"]): continue
    try:
        ok = struct_ok(d)
    except Exception: continue
    # DENY inputs that fail earlier in the priority order, and the six scenario fixtures, are not accepted inputs
    if name.startswith("deny_") or (name.startswith("scen_") and name != "scen_M4.json"):
        skipped += 1; continue
    acc += 1; bad += not ok
ref = 0
for tag in ("G9", "G6", "G3", "M1", "M2", "M3"):
    d = json.load(open(os.path.join(H, "fixtures_v3", f"scen_{tag}.json"))); ref += not struct_ok(d)
out.append("== E: FIX-R2-1 scenario structure (half_delta 1/20, chance_pilot 1/4)")
out.append(f"   accepted two-stage fixtures_v3 checked: {acc}; structure violations among them: {bad}; deny_* and scen_* refusal fixtures not counted as accepted: {skipped}; Checker G9/G6/G3 and M1/M2/M3 violating the structure: {ref}/6")

# F: bit bounds re-derived (26-digit two-stage parts; 24-digit one-stage parts)
E2 = max(n * min(512, 1023 // n) + n * 16 * 256 for n in range(1, 5))
b2 = ((10 ** 26 - 1) ** E2).bit_length(); b1 = ((10 ** 24 - 1) ** 512).bit_length()
def rule_bits(path):
    d = json.load(open(path)); tot = F(1)
    for h in d["hypotheses"]:
        tot *= binom_window(h["units"], h["lo"], h["hi"], F(h["working"]))
    unred = 1
    for h in d["hypotheses"]: unred *= F(h["working"]).denominator ** h["units"]
    return max(tot.numerator.bit_length(), tot.denominator.bit_length()), unred.bit_length()
m1 = rule_bits(os.path.join(H, "fixtures_v3", "bits_stage1_m1.json")); at = rule_bits(os.path.join(H, "fixtures_v3", "bits_stage1_at.json"))
out.append("== F: bit bounds")
out.append(f"   two-stage: E = {E2}; ((10^26-1)^E).bit_length() = {b2}; v3 BIT_BUDGET target 1503186; equal: {b2 == 1503186}")
out.append(f"   one-stage: ((10^24-1)^512).bit_length() = {b1}; target 40820; equal: {b1 == 40820}")
out.append(f"   one-stage cap-1 fixture bits_stage1_m1 rule bits {max(m1)} (40819: {max(m1) == 40819}); cap fixture bits_stage1_at rule bits {max(at)} (40820: {max(at) == 40820})")
# G: S2 repeat-audit numbers (F25, F26)
r = F(211, 250); catch = 1 - r ** 18   # r = per-run no-damage rate 0.844 = 211/250
p27 = binom_window(30, 27, 30, catch); e_lo = binom_window(30, 27, 30, F(952, 1000)); e_hi = binom_window(30, 27, 30, F(954, 1000)); p28 = binom_window(30, 28, 30, catch)
out.append("== G: Soft 2 repeat-audit numbers at the exact catch rate 1-(211/250)^18")
out.append(f"   exact catch rate ~{dec(catch)}; lo=27 exact ~{dec(p27)}; lo=27 at interval ends 952/1000 ~{dec(e_lo)} and 954/1000 ~{dec(e_hi)}; lo=28 exact ~{dec(p28)}")
open(os.path.join(OUTD, "oracle_v4.out"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
