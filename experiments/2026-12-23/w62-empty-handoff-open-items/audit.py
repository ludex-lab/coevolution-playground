"""Pre-run audit for W62 hypotheses. Uses the prototype generator on audit seeds 20001..21000 (working)
and a chance model on the same seeds (each reader lists each still-open item independently with probability 1/2).
Usage: python3 -I -B audit.py --out DIR   (new empty folder outside this script folder). Writes DIR/audit.out."""
import os, random, sys
from fractions import Fraction as F
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__)); sys.path.insert(0, H)
import empty_handoff as E
AUDIT = range(20001, 21001)
HYP = [("H1", "overwrite hidden >= 79/100", lambda h: F(h["overwrite"][0], h["overwrite"][1]) >= F(79, 100)),
       ("H2", "carry hidden <= 9/50", lambda h: F(h["carry"][0], h["carry"][1]) <= F(9, 50)),
       ("H3", "overwrite hidden - carry hidden >= 61/100", lambda h: F(h["overwrite"][0], h["overwrite"][1]) - F(h["carry"][0], h["carry"][1]) >= F(61, 100)),
       ("H4", "replay hidden - carry hidden >= 9/20", lambda h: F(h["replay"][0], h["replay"][1]) - F(h["carry"][0], h["carry"][1]) >= F(9, 20))]

def working(seed):
    o = dict(E.DEFAULTS); o["seed"] = seed
    st, vil, log = E.simulate(o)
    return {r: (st[r]["hidden"], st[r]["open"]) for r in E.READERS}

def chance(seed):
    o = dict(E.DEFAULTS); rng = random.Random(seed); op = 0; hid = {r: 0 for r in E.READERS}
    for c in range(o["chains"]):
        hops, oe, rs = E.gen_chain(rng, o); op += len(oe)
        for r in E.READERS:
            hid[r] += sum(1 for it in oe if rng.random() >= 0.5)
    return {r: (hid[r], op) for r in E.READERS}

def main(argv):
    if len(argv) != 2 or argv[0] != "--out":
        sys.stderr.write("DENY bad_args: usage audit.py --out DIR\n"); return 2
    out = argv[1]; real = os.path.realpath(out)
    if real == H or real.startswith(H + os.sep) or (os.path.lexists(out) and os.listdir(out)):
        sys.stderr.write("DENY bad_out: --out must be a new empty folder outside the script folder\n"); return 2
    W = [working(s) for s in AUDIT]; C = [chance(s) for s in AUDIT]
    L = [f"== W62 pre-run audit, seeds {AUDIT[0]}..{AUDIT[-1]} ({len(AUDIT)} seeds), chains=300 each",
         "chance model: each reader lists each still-open item independently with probability 1/2"]
    for hid, text, fn in HYP:
        w = sum(1 for h in W if fn(h)); c = sum(1 for h in C if fn(h))
        L.append(f"{hid} {text} | P(HELD|working)={w}/{len(W)}={F(w, len(W))} | P(HELD|chance)={c}/{len(C)}={F(c, len(C))}")
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "audit.out"), "x").write("\n".join(L) + "\n"); print("\n".join(L)); return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
