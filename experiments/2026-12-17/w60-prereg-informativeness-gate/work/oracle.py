"""W60 independent oracle (stdlib, exact Fractions). Written from the PACK spec, not from gate.py: it does not import
gate.py, uses no math.comb (binomial coefficients come from a Pascal row), and shares no function name with gate.py.
Part A recomputes every P(HELD) printed in the pinned scenario outputs. Part B checks paper numbers (oracle lines).
Run: python3 -B oracle.py --out DIR   (reads fixtures/ and pinned/ next to this file, writes DIR/oracle.out)"""
import json, os, re, sys
from fractions import Fraction
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
OUTD = os.path.abspath(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
if OUTD is None or OUTD == H: sys.exit("usage: oracle.py --out DIR")

def pascal(n):
    row = [1]
    for _ in range(n): row = [1] + [row[i] + row[i + 1] for i in range(len(row) - 1)] + [1]
    return row
def window_prob(n, lo, hi, p):
    row = pascal(n); q = 1 - p; total = Fraction(0)
    for j in range(lo, hi + 1): total += row[j] * p ** j * q ** (n - j)
    return total
def fmt(x):
    if x is None: return "n/a"
    scaled = x * 10 ** 6; whole = scaled.numerator // scaled.denominator
    if (scaled - whole) * 2 >= 1: whole += 1
    s = str(whole).rjust(7, "0"); dec = s[:-6] + "." + s[-6:]
    return (f"{x.numerator}/{x.denominator}~{dec}" if len(str(x.denominator)) <= 24 else f"~{dec}")

out = ["== W60 independent oracle", "== A: every P(HELD) in pinned scenario outputs"]
agree = total = 0
for name in sorted(os.listdir(os.path.join(H, "pinned"))):
    d = json.load(open(os.path.join(H, "fixtures", name[:-4] + ".json")))
    pinned = open(os.path.join(H, "pinned", name)).read().splitlines()
    rule = {k: Fraction(1) for k in ("working", "half", "chance")}
    for h in d["hypotheses"]:
        vals = {}
        for k in ("working", "half", "chance"):
            vals[k] = None if h[k] is None else window_prob(h["units"], h["lo"], h["hi"], Fraction(h[k]))
            rule[k] = None if (vals[k] is None or rule[k] is None) else rule[k] * vals[k]
        line = next(l for l in pinned if l.startswith(f"hyp {h['id']} "))
        for k in ("working", "half", "chance"):
            total += 1; agree += f" {k}={fmt(vals[k])} " in line + " "
    line = next(l for l in pinned if l.startswith("rule ALL "))
    for k in ("working", "half", "chance"):
        total += 1; agree += f" {k}={fmt(rule[k])} " in line + " "
out.append(f"   values agreeing with gate.py pinned output: {agree}/{total}")

out.append("== B: oracle lines from papers (exact arithmetic; float-only claims are not checked here)")
# arXiv 2612.15554: 5 of 64 unassisted vs 4 of 64 fully equipped; odds ratio 0.79
orr = Fraction(4 * (64 - 5), 5 * (64 - 4))
out.append(f"   2612.15554 odds ratio (4/60)/(5/59) = {orr} ~ {fmt(orr)[-8:]}; rounds to 0.79: {round(orr * 100) == 79}")
# Fisher exact two-sided, observed 5/64 vs 0/64 (failures eliminated in the second arm), margins 64/64 and 5 failures
row128 = pascal(128); row64 = pascal(64)
probs = [Fraction(row64[k] * row64[5 - k], row128[5]) for k in range(6)]
pv = sum(x for x in probs if x <= probs[5])
out.append(f"   2612.15554 Fisher two-sided p (5/64 vs 0/64) = {pv} ~ {fmt(pv)[-8:]}; rounds to .058: {round(pv * 1000) == 58}")
# arXiv 2608.15286: per-run damage 0.156 -> clean-run probability 211/250
clean = Fraction(211, 250)
k18 = min(k for k in range(1, 100) if clean ** k < Fraction(1, 20)); k4 = max(k for k in range(1, 100) if clean ** k > Fraction(1, 2))
out.append(f"   2608.15286 first k with P(zero damage in k runs) < 1/20 at p=0.156: {k18} (claim: roughly 18): {k18 == 18}")
out.append(f"   2608.15286 last k with P(clean audit) > 1/2: {k4} (claim: better than even odds through k=4): {k4 == 4}")
# #208 README (playground): chance of >= 4 of 5 matches when each match has probability 1/4
c = window_prob(5, 4, 5, Fraction(1, 4))
out.append(f"   #208 chance P(>=4 of 5 | 1/4) = {c} ~ {fmt(c)[-8:]} (README: about 0.016): {round(c * 1000) == 16}")
w, hf = window_prob(5, 4, 5, Fraction(77, 80)), window_prob(5, 4, 5, Fraction(7, 9))
out.append(f"   #208 reconstruction (our choice of unit rates, not from #208 code): working 77/80 -> {fmt(w)[-8:]} (README ~0.987): {round(w * 1000) == 987}; half 7/9 -> {fmt(hf)[-8:]} (README ~0.69): {round(hf * 100) == 69}")
open(os.path.join(OUTD, "oracle.out"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
