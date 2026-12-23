"""W62 prototype: w62-empty-handoff-open-items (stdlib only, clean-room).

Synthetic chains of scripted handoffs. Each chain has 3 items that are opened at hop 0..2 and may be
resolved later. Each hop writes a packet listing the items it considers open. A hop can be EMPTY
(writes an empty packet) or can DROP the lowest-id listed item (budget). Four readers report which
items are open at the end of the chain:
  overwrite : trust the final packet (an empty hop wipes the list)
  carry     : trust the final packet, but empty hops forward the list they received
  replay    : trust the final packet, but start at the final hop and walk back while the current
              hop's EMPTY flag is set (at most BACK hops), then start from the overwrite packet of the
              landing hop and re-apply only the logged open/resolve events after it
  fold      : ignore packets and fold the logged open/resolve events (reference reader)
Scored per item: an item still open at the end but missing from the reader's list is HIDDEN; a
resolved item still on the reader's list is FALSE_OPEN. Chains are labelled Naru, Yeoul, Batang by
index mod 3 and reported in that fixed order, never ranked, never pooled into one village number.
All rates are exact Fractions.

Usage: python3 -I -B empty_handoff.py --out DIR [--seed N] [--chains N] [--p-empty A/B]
                                     [--p-resolve A/B] [--p-drop A/B] [--back K]
--out must be a new empty folder, not this script's folder, inside it, or above it.
Writes DIR/results.out and DIR/chains.jsonl. Exit 0 when the run completes; exit 2 DENY (empty
stdout, one stderr line) for bad arguments.
"""
import json, os, random, sys
from fractions import Fraction
sys.dont_write_bytecode = True

H = os.path.dirname(os.path.realpath(__file__))
HOPS = 5
ITEMS = 3
BACK = 2
VILLAGES = ("Naru", "Yeoul", "Batang")
READERS = ("overwrite", "carry", "replay", "fold")
MAX_CHAINS = 4998  # multiple of 3
MAX_HOPS = 12
SEED_BITS = 32

DEFAULTS = {"seed": None, "chains": 300, "p_empty": Fraction(3, 10), "p_resolve": Fraction(3, 20),
            "p_drop": Fraction(1, 10), "back": BACK}

class Deny(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code); self.code = code; self.detail = detail

def digits(s):
    return len(s) > 0 and all("0" <= ch <= "9" for ch in s)

def parse_int(s, name, lo, hi):
    if not digits(s) or (len(s) > 1 and s[0] == "0") or len(s) > 10:
        raise Deny("bad_int", name)
    v = int(s)
    if not lo <= v <= hi:
        raise Deny("out_of_range", name)
    return v

def parse_frac(s, name):
    parts = s.split("/")
    if len(parts) != 2 or not all(digits(p) and len(p) <= 4 and (len(p) == 1 or p[0] != "0") for p in parts):
        raise Deny("bad_rational", name)
    a, b = int(parts[0]), int(parts[1])
    if b == 0:
        raise Deny("bad_rational", name)
    if a > b:
        raise Deny("out_of_range", name)
    return Fraction(a, b)

def parse_args(argv):
    opts = dict(DEFAULTS); out = None; seen = set()
    i = 0
    keys = {"--out": "out", "--seed": "seed", "--chains": "chains", "--p-empty": "p_empty",
            "--p-resolve": "p_resolve", "--p-drop": "p_drop", "--back": "back"}
    while i < len(argv):
        k = argv[i]
        if k not in keys:
            raise Deny("bad_args", "unknown option")
        if i + 1 >= len(argv):
            raise Deny("bad_args", "missing value")
        if k in seen:
            raise Deny("bad_args", "repeated option")
        seen.add(k); v = argv[i + 1]; i += 2
        name = keys[k]
        if name == "out": out = v
        elif name == "seed": opts["seed"] = parse_int(v, "seed", 0, 2 ** SEED_BITS - 1)
        elif name == "chains": opts["chains"] = parse_int(v, "chains", 3, MAX_CHAINS)
        elif name == "back": opts["back"] = parse_int(v, "back", 0, MAX_HOPS)
        else: opts[name] = parse_frac(v, name.replace("_", "-"))
    if out is None:
        raise Deny("bad_args", "--out is required")
    if opts["seed"] is None:
        raise Deny("bad_args", "--seed is required")
    if opts["chains"] % 3 != 0:
        raise Deny("out_of_range", "chains must be a multiple of 3")
    real = os.path.realpath(out)
    if real == H or real.startswith(H + os.sep) or H.startswith(real + os.sep):
        raise Deny("bad_out", "--out must not be the script folder, inside it, or above it")
    if os.path.lexists(out) and (os.path.islink(out) or not os.path.isdir(out) or os.listdir(out)):
        raise Deny("bad_out", "--out must be a new empty folder")
    return out, opts

def bern(rng, p):
    return rng.random() < float(p)  # generator only; all reported rates are exact Fractions

def gen_chain(rng, o):
    opened = {it: rng.randrange(0, 3) for it in range(ITEMS)}
    resolved = {}; hops = []
    for h in range(HOPS):
        ev = []
        for it in range(ITEMS):
            if opened[it] == h:
                ev.append(["open", it])
            elif opened[it] < h and it not in resolved and bern(rng, o["p_resolve"]):
                resolved[it] = h; ev.append(["resolve", it])
        hops.append({"ev": ev, "empty": bern(rng, o["p_empty"]), "drop": bern(rng, o["p_drop"])})
    return hops, {it for it in opened if it not in resolved}, set(resolved)

def packets(hops, carry_empty):
    inb = set(); outs = []
    for hp in hops:
        if hp["empty"] and not carry_empty:
            out = set()
        else:
            out = set(inb)
            for k, it in hp["ev"]:
                if k == "open": out.add(it)
                else: out.discard(it)
        if hp["drop"] and out:
            out.discard(min(out))
        outs.append(sorted(out)); inb = out
    return outs

def fold(hops):
    s = set()
    for hp in hops:
        for k, it in hp["ev"]:
            if k == "open": s.add(it)
            else: s.discard(it)
    return s

def replay(hops, outs, back):
    j = len(hops) - 1
    while j >= 0 and hops[j]["empty"] and back > 0:
        j -= 1; back -= 1
    s = set() if j < 0 else set(outs[j])
    for hp in hops[j + 1:]:
        for k, it in hp["ev"]:
            if k == "open": s.add(it)
            else: s.discard(it)
    return s

def readers(hops, back):
    o1 = packets(hops, False); o2 = packets(hops, True)
    return {"overwrite": set(o1[-1]), "carry": set(o2[-1]), "replay": replay(hops, o1, back),
            "fold": fold(hops)}, o1, o2

def fr(a, b):
    return str(Fraction(a, b)) if b else "unmeasured"

def simulate(o):
    rng = random.Random(o["seed"])
    st = {r: {"open": 0, "hidden": 0, "resolved": 0, "false_open": 0} for r in READERS}
    vil = {v: {r: [0, 0] for r in READERS} for v in VILLAGES}
    log = []
    for c in range(o["chains"]):
        hops, open_end, resolved = gen_chain(rng, o)
        fin, o1, o2 = readers(hops, o["back"])
        v = VILLAGES[c % 3]
        for r in READERS:
            for it in open_end:
                st[r]["open"] += 1; vil[v][r][1] += 1
                if it not in fin[r]:
                    st[r]["hidden"] += 1; vil[v][r][0] += 1
            for it in resolved:
                st[r]["resolved"] += 1
                if it in fin[r]:
                    st[r]["false_open"] += 1
        log.append({"chain": c, "village": v, "hops": hops, "packets_overwrite": o1, "packets_carry": o2,
                    "open_at_end": sorted(open_end), "resolved": sorted(resolved),
                    "readers": {r: sorted(fin[r]) for r in READERS}})
    return st, vil, log

def report(o, st, vil):
    L = ["== W62 empty-handoff-open-items (prototype)"]
    L.append(f"seed={o['seed']} chains={o['chains']} hops={HOPS} items={ITEMS} p_empty={o['p_empty']} "
             f"p_resolve={o['p_resolve']} p_drop={o['p_drop']} back={o['back']}")
    for r in READERS:
        s = st[r]
        L.append(f"reader {r} hidden={s['hidden']}/{s['open']}={fr(s['hidden'], s['open'])} "
                 f"false_open={s['false_open']}/{s['resolved']}={fr(s['false_open'], s['resolved'])}")
    for v in VILLAGES:
        L.append(f"village {v} " + " ".join(
            f"{r}_hidden={vil[v][r][0]}/{vil[v][r][1]}={fr(vil[v][r][0], vil[v][r][1])}" for r in READERS))
    return L

def main(argv):
    try:
        out, o = parse_args(argv)
    except Deny as e:
        sys.stderr.write(f"DENY {e.code}: {e.detail}\n"); return 2
    st, vil, log = simulate(o)
    os.makedirs(out, exist_ok=True)
    text = "\n".join(report(o, st, vil)) + "\n"
    with open(os.path.join(out, "results.out"), "x") as f:
        f.write(text)
    with open(os.path.join(out, "chains.jsonl"), "x") as f:
        for row in log:
            f.write(json.dumps(row, sort_keys=True) + "\n")
    sys.stdout.write(text)
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
