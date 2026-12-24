"""W63 v3 informativeness audit (stdlib). Usage: python3 -I -B audit.py --out DIR
Audit seeds 70001..71000. For H1-H5 reports P(HELD|working), P(HELD|nofa null) and P(HELD|chance reference),
following PREREG.md. The nofa-null value of H3 and H5 uses a second independent nofa draw (nofa_b);
the chance-reference value of H4 uses a second independent permutation (chance_b).
--out must be a new empty folder, not this script's folder, inside it, or above it. Exit 0 done, 2 DENY."""
import os, random, sys
from fractions import Fraction
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, H)
import best_of_n as B

FIRST, LAST = 70001, 71000

def gains(data):
    r = B.rates(data)
    og = r[-1][1] - r[0][1]; tg = r[-1][2] - r[0][2]
    return og, tg, og - tg

def perm(faulty, seed, salt):
    labels = [a for row in faulty for (_, a) in row]
    random.Random(seed ^ salt).shuffle(labels)
    return B.relabel(faulty, labels)

def evaluate(seed):
    o = dict(B.DEFAULTS); tasks = o["tasks"]
    faulty = B.gen(random.Random(seed), tasks, o["p"], o["r"], o["f"])
    nofa = B.gen(random.Random(seed ^ 0x5A5A5A5A), tasks, o["p"], o["r"], Fraction(0))
    nofa_b = B.gen(random.Random(seed ^ 0x6C6C6C6C), tasks, o["p"], o["r"], Fraction(0))
    chance = perm(faulty, seed, 0x33333333)
    chance_b = perm(faulty, seed, 0x43434343)
    ogf, tgf, mf = gains(faulty); ogn, tgn, mn = gains(nofa); ognb, _, mnb = gains(nofa_b)
    ogc, tgc, mc = gains(chance); _, tgcb, _ = gains(chance_b)
    b1, b2, b3, b4, b5 = Fraction(27, 80), Fraction(21, 80), Fraction(-223, 1000), Fraction(9, 80), Fraction(27, 80)
    working = [mf >= b1, tgf <= b2, ogf - ogn <= b3, tgf - tgc >= b4, mf - mn >= b5]
    null = [mn >= b1, tgn <= b2, ognb - ogn <= b3, tgn - tgc >= b4, mnb - mn >= b5]
    ref = [mc >= b1, tgc <= b2, ogc - ogn <= b3, tgcb - tgc >= b4, mc - mn >= b5]
    return working, null, ref

def main(argv):
    if len(argv) != 2 or argv[0] != "--out":
        sys.stderr.write("DENY bad_args: usage audit.py --out DIR\n"); return 2
    out = argv[1]; real = os.path.realpath(out)
    if real == H or real.startswith(H + os.sep) or H.startswith(real + os.sep) or (os.path.lexists(out) and (not os.path.isdir(out) or os.listdir(out))):
        sys.stderr.write("DENY bad_out: --out must be a new empty folder outside the script folder\n"); return 2
    w = [0] * 5; z = [0] * 5; c = [0] * 5; N = 0
    for seed in range(FIRST, LAST + 1):
        hw, hz, hc = evaluate(seed)
        for k in range(5):
            w[k] += hw[k]; z[k] += hz[k]; c[k] += hc[k]
        N += 1
    L = ["audit seeds %d..%d n=%d primary_null=nofa chance=reference_arm_not_null" % (FIRST, LAST, N)]
    for k, name in enumerate(("H1", "H2", "H3", "H4", "H5_reported")):
        L.append("%s P(HELD|working)=%d/%d P(HELD|nofa_null)=%d/%d P(HELD|chance_reference)=%d/%d" % (name, w[k], N, z[k], N, c[k], N))
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "audit.out"), "w") as fh:
        fh.write("\n".join(L) + "\n")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
