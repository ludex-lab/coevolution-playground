"""W63 v3 prototype: w63-best-of-n-verifier-mirage (stdlib only, clean-room).

Each synthetic task has up to 32 candidate attempts. Attempt i of a task is valid with probability p.
One verifier labels every attempt: a valid attempt is accepted with probability r (recall), an invalid
attempt is accepted with probability f (false-accept rate). The same attempts and labels are reused at
every budget n in (1, 2, 4, 8, 16, 32). Best-of-n returns the first accepted attempt among the first n
(or nothing). official_n = share of tasks where an attempt is returned; oracle_n = share of tasks
where the returned attempt is valid. Reported rates are exact Fractions.

Arms:
  faulty  : the declared (p, r, f)
  nofa    : the same p and r with f = 0 (control: every accepted attempt is valid)
Chance:    labels permuted across all attempts of the faulty arm (same accept count, decoupled).
Labels Naru, Yeoul, Batang are given to tasks by index mod 3 and reported in that fixed order,
never ranked and never pooled into a village comparison.

Arms: faulty (working), nofa (primary null, f = 0), chance (reference arm, permuted labels, not a null).

Verdict inputs:
  --oracle measured|unmeasured     (default measured); unmeasured -> HOLD oracle_unmeasured
  --as-of N --expiry N --on-expiry HOLD|ESCALATE   (all three or none; integers 0..1000)
                                   expired iff as-of > expiry; expired -> the declared on_expiry
Order: DENY, then unmeasured HOLD, then expiry, then HEALTHY. No wall clock.

Usage: python3 -I -B best_of_n.py --out DIR --seed N [--tasks N] [--p A/B] [--r A/B] [--f A/B]
                                    [--oracle V] [--as-of N --expiry N --on-expiry V]
--out must be a new empty folder, not this script's folder, inside it, or above it.
Writes DIR/results.out. Exit 0 HEALTHY; exit 1 HOLD or ESCALATE (first stdout token); exit 2 DENY
(empty stdout, one stderr line `DENY <code>: <detail>`, no traceback).
"""
import os, random, sys
from fractions import Fraction
sys.dont_write_bytecode = True

H = os.path.dirname(os.path.realpath(__file__))
BUDGETS = (1, 2, 4, 8, 16, 32)
MAXN = 32
VILLAGES = ("Naru", "Yeoul", "Batang")
TASKS_MIN, TASKS_MAX = 3, 3000
SEED_MAX = 2 ** 32 - 1
AGE_MAX = 1000
DEFAULTS = {"tasks": 600, "p": Fraction(1, 4), "r": Fraction(7, 10), "f": Fraction(3, 10)}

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
    if len(parts) != 2 or not all(digits(x) and len(x) <= 4 and (len(x) == 1 or x[0] != "0") for x in parts):
        raise Deny("bad_rational", name)
    a, b = int(parts[0]), int(parts[1])
    if b == 0:
        raise Deny("bad_rational", name)
    if a > b:
        raise Deny("out_of_range", name)
    return Fraction(a, b)

DENY_ORDER = ("bad_args", "non_ascii", "repeated_option", "bad_int", "bad_rational", "bad_enum",
              "out_of_range", "missing_required", "bad_out")

def parse_args(argv):
    opts = dict(DEFAULTS); opts["seed"] = None
    opts.update({"oracle": "measured", "as_of": None, "expiry": None, "on_expiry": None})
    out = None; seen = set(); errs = []
    keys = {"--out": "out", "--seed": "seed", "--tasks": "tasks", "--p": "p", "--r": "r", "--f": "f",
            "--oracle": "oracle", "--as-of": "as_of", "--expiry": "expiry", "--on-expiry": "on_expiry"}
    i = 0
    while i < len(argv):
        k = argv[i]
        if not k.isascii() or k not in keys:
            errs.append(("bad_args", "unknown option")); i += 1
            if i < len(argv) and not argv[i].startswith("--"):
                i += 1
            continue
        if i + 1 >= len(argv) or argv[i + 1].startswith("--"):
            errs.append(("bad_args", "missing value")); i += 1; continue
        v = argv[i + 1]; i += 2
        if k in seen:
            errs.append(("repeated_option", k))
        seen.add(k)
        if not v.isascii():
            errs.append(("non_ascii", "non-ascii value")); continue
        name = keys[k]
        try:
            if name == "out": out = v
            elif name == "seed": opts["seed"] = parse_int(v, "seed", 0, SEED_MAX)
            elif name == "tasks": opts["tasks"] = parse_int(v, "tasks", TASKS_MIN, TASKS_MAX)
            elif name in ("as_of", "expiry"): opts[name] = parse_int(v, name.replace("_", "-"), 0, AGE_MAX)
            elif name == "oracle":
                if v not in ("measured", "unmeasured"):
                    raise Deny("bad_enum", "oracle")
                opts["oracle"] = v
            elif name == "on_expiry":
                if v not in ("HOLD", "ESCALATE"):
                    raise Deny("bad_enum", "on-expiry")
                opts["on_expiry"] = v
            else: opts[name] = parse_frac(v, name)
        except Deny as d:
            errs.append((d.code, d.detail))
    if opts["tasks"] % 3 != 0:
        errs.append(("out_of_range", "tasks must be a multiple of 3"))
    if opts["p"] == 0:
        errs.append(("out_of_range", "p must be above 0"))
    trio = [opts["as_of"] is not None, opts["expiry"] is not None, opts["on_expiry"] is not None]
    if any(trio) and not all(trio):
        errs.append(("missing_required", "--as-of, --expiry and --on-expiry go together"))
    if out is None:
        errs.append(("missing_required", "--out is required"))
    if opts["seed"] is None:
        errs.append(("missing_required", "--seed is required"))
    if out is not None:
        real = os.path.realpath(out)
        if real == H or real.startswith(H + os.sep) or H.startswith(real + os.sep):
            errs.append(("bad_out", "--out must not be the script folder, inside it, or above it"))
        elif os.path.lexists(out) and (os.path.islink(out) or not os.path.isdir(out) or os.listdir(out)):
            errs.append(("bad_out", "--out must be a new empty folder"))
    if errs:
        code, detail = min(errs, key=lambda e: DENY_ORDER.index(e[0]))
        raise Deny(code, detail)
    return out, opts

def bern(rng, q):
    return rng.random() < float(q)  # generator only; all reported rates are exact Fractions

def gen(rng, tasks, p, r, f):
    data = []
    for _ in range(tasks):
        row = []
        for _ in range(MAXN):
            v = bern(rng, p)
            acc = bern(rng, r) if v else bern(rng, f)
            row.append((v, acc))
        data.append(row)
    return data

def relabel(data, labels):
    it = iter(labels); out = []
    for row in data:
        out.append([(v, next(it)) for (v, _) in row])
    return out

def selected(row, n):
    for i in range(n):
        if row[i][1]:
            return row[i]
    return None

def rates(data, idx=None):
    rows = data if idx is None else [data[i] for i in idx]
    m = len(rows); res = []
    for n in BUDGETS:
        off = orc = 0
        for row in rows:
            s = selected(row, n)
            if s is not None:
                off += 1
                if s[0]:
                    orc += 1
        res.append((n, Fraction(off, m), Fraction(orc, m)))
    return res

def fs(x):
    return "%s (~%.4f)" % (x, float(x))

def arm_lines(name, data, tasks):
    lines = []
    r = rates(data)
    for n, o, t in r:
        lines.append("%s n=%d official=%s oracle=%s" % (name, n, fs(o), fs(t)))
    og = r[-1][1] - r[0][1]; tg = r[-1][2] - r[0][2]
    lines.append("%s official_gain_1_to_32=%s oracle_gain_1_to_32=%s mirage=%s" % (name, fs(og), fs(tg), fs(og - tg)))
    for vi, vil in enumerate(VILLAGES):
        rv = rates(data, [i for i in range(tasks) if i % 3 == vi])
        lines.append("%s village=%s tasks=%d oracle_n1=%s oracle_n32=%s" % (name, vil, len(range(vi, tasks, 3)), fs(rv[0][2]), fs(rv[-1][2])))
    return lines, og, tg

def run(out, o):
    rng = random.Random(o["seed"])
    faulty = gen(rng, o["tasks"], o["p"], o["r"], o["f"])
    rng2 = random.Random(o["seed"] ^ 0x5A5A5A5A)
    nofa = gen(rng2, o["tasks"], o["p"], o["r"], Fraction(0))
    labels = [acc for row in faulty for (_, acc) in row]
    rng3 = random.Random(o["seed"] ^ 0x33333333)
    rng3.shuffle(labels)
    chance = relabel(faulty, labels)
    labels_b = [acc for row in faulty for (_, acc) in row]
    rng4 = random.Random(o["seed"] ^ 0x43434343)
    rng4.shuffle(labels_b)
    chance_b = relabel(faulty, labels_b)
    L = ["w63-best-of-n-verifier-mirage seed=%d tasks=%d p=%s r=%s f=%s" % (o["seed"], o["tasks"], o["p"], o["r"], o["f"])]
    lf, ogf, tgf = arm_lines("faulty", faulty, o["tasks"]); L += lf
    ln, ogn, tgn = arm_lines("nofa_null", nofa, o["tasks"]); L += ln
    lc, ogc, tgc = arm_lines("chance_reference", chance, o["tasks"]); L += lc
    rc_b = rates(chance_b); tgcb = rc_b[-1][2] - rc_b[0][2]
    L.append("chance_reference_b oracle_gain_1_to_32=%s" % fs(tgcb))
    h1 = ogf - tgf; h2 = tgf; h3 = ogf - ogn
    L.append("H1 faulty mirage >= 27/80 : %s : %s" % (fs(h1), "HELD" if h1 >= Fraction(27, 80) else "FAILED"))
    L.append("H2 faulty oracle_gain_1_to_32 <= 21/80 : %s : %s" % (fs(h2), "HELD" if h2 <= Fraction(21, 80) else "FAILED"))
    L.append("H3 faulty official_gain - nofa official_gain <= -223/1000 : %s : %s" % (fs(h3), "HELD" if h3 <= Fraction(-223, 1000) else "FAILED"))
    h4 = tgf - tgc; h5 = (ogf - tgf) - (ogn - tgn)
    L.append("H4 faulty oracle_gain - chance oracle_gain >= 9/80 : %s : %s" % (fs(h4), "HELD" if h4 >= Fraction(9, 80) else "FAILED"))
    L.append("H5 reported faulty mirage - nofa mirage >= 27/80 : %s : %s" % (fs(h5), "HELD" if h5 >= Fraction(27, 80) else "FAILED"))
    L.append("primary_null=nofa chance=reference_arm_not_null")
    verdict, reason = decide(o)
    L.append("verdict=%s reason=%s on_unmeasured=HOLD" % (verdict, reason))
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "results.out"), "w", encoding="ascii", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    sys.stdout.write("%s %s\n" % (verdict, reason))
    return 0 if verdict == "HEALTHY" else 1

def decide(o):
    if o["oracle"] == "unmeasured":
        return "HOLD", "oracle_unmeasured"
    if o["as_of"] is not None and o["as_of"] > o["expiry"]:
        return o["on_expiry"], "expired"
    return "HEALTHY", "measured"

def main(argv):
    try:
        out, o = parse_args(argv)
        return run(out, o)
    except Deny as d:
        sys.stderr.write("DENY %s%s\n" % (d.code, (": " + d.detail) if d.detail else ""))
        return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
