"""Independent integer-only oracle for the W56 gate (shares no code with proto.py; no fractions module).

Every comparison is an integer cross-multiplication. Input: an already-validated JSON document (dict).
lines(doc) returns the 14 output lines the CLI must print for that document.
"""
import itertools
import math

ORDER6 = ("format", "scale", "threshold", "order", "sample_n", "rule")


def ratio(s):
    if "/" in s:
        a, b = s.split("/")
        return int(a), int(b)
    return int(s), 1


def red(n, d):
    g = math.gcd(n, d)
    n, d = n // g, d // g
    return str(n) if d == 1 else "%d/%d" % (n, d)


def cell_value(doc, fmt, k, t, order, n, rule):
    col = doc["formats"].index(fmt)
    tn, td = ratio(t)
    acc = {}
    tot = {}
    for arm in ("a", "b"):
        ids = sorted(it["id"] for it in doc["items"] if it["arm"] == arm)
        if order == "desc":
            ids = list(reversed(ids))
        elif order == "odd_first":
            ids = [ids[i] for i in range(1, len(ids), 2)] + [ids[i] for i in range(0, len(ids), 2)]
        by = {it["id"]: it for it in doc["items"]}
        bs = [(by[i]["scores"][col] * k) // 101 for i in ids[:n]]
        acc[arm] = sum(1 for b in bs if b * td >= tn * (k - 1))
        tot[arm] = sum(bs)
    if rule == "ratio_band":
        hi, lo = max(acc["a"], acc["b"]), min(acc["a"], acc["b"])
        if hi == 0:
            return "U"
        fn, fd = ratio(doc["ratio_floor"])
        if lo * fd >= fn * hi:
            return "T"
        return "A" if acc["a"] > acc["b"] else "B"
    bn, bd = ratio(doc["band"])
    if rule == "rate_gap":
        num, den = acc["a"] - acc["b"], n
    else:
        num, den = tot["a"] - tot["b"], (k - 1) * n
    if num * bd > bn * den:
        return "A"
    if num * bd < -bn * den:
        return "B"
    return "T"


def lines(doc):
    lv = [doc["dims"][d]["levels"] for d in ORDER6]
    bidx = tuple(lv[i].index(doc["dims"][d]["base"]) for i, d in enumerate(ORDER6))
    grid = {}
    for ix in itertools.product(*[range(len(x)) for x in lv]):
        grid[ix] = cell_value(doc, *[lv[i][ix[i]] for i in range(6)])
    base = grid[bidx]
    rest = [ix for ix in grid if ix != bidx]
    un = sum(1 for ix in rest if grid[ix] == "U")
    me = len(rest) - un
    known = base != "U"

    def moved(c):
        return c != "U" and c != base

    flips = sum(1 for ix in rest if moved(grid[ix])) if known else None
    revs = sum(1 for ix in rest if base in "AB" and grid[ix] in "AB" and grid[ix] != base) if known else None
    sw = []
    for i in range(6):
        alts = [bidx[:i] + (j,) + bidx[i + 1:] for j in range(len(lv[i])) if j != bidx[i]]
        sw.append((sum(1 for a in alts if moved(grid[a])) if known else None, len(alts)))
    pr = []
    for i in range(6):
        f = t = s = 0
        for ix in grid:
            for j in range(ix[i] + 1, len(lv[i])):
                jx = ix[:i] + (j,) + ix[i + 1:]
                if grid[ix] == "U" or grid[jx] == "U":
                    s += 1
                elif grid[ix] != grid[jx]:
                    f += 1
                    t += 1
                else:
                    t += 1
        pr.append((f, t, s))
    swf = sum(x for x, _ in sw) if known else None
    hn, hd = ratio(doc["healthy_max"])
    en, ed = ratio(doc["escalate_min"])
    if not known:
        head = "HOLD baseline_unmeasured"
    elif un:
        head = "HOLD unmeasured_cells"
    elif me == 0:
        head = "HOLD no_alternatives"
    elif flips * ed >= en * me:
        head = "ESCALATE fragile"
    elif swf == 0 and flips * hd > hn * me:
        head = "ESCALATE interaction_only"
    elif flips * hd <= hn * me:
        head = "HEALTHY robust"
    else:
        head = "HOLD between_bands"
    # most fragile: largest f/t among t > 0, compare by cross-multiplication; earliest wins
    best = None
    for i in range(6):
        f, t, _ = pr[i]
        if t == 0:
            continue
        if best is None or f * pr[best][1] > pr[best][0] * t:
            best = i
    if best is None or pr[best][0] == 0:
        frag, ties = "none", "none"
    else:
        bf, bt = pr[best][0], pr[best][1]
        tl = [ORDER6[i] for i in range(6) if pr[i][1] and pr[i][0] * bt == bf * pr[i][1]]
        frag, ties = ORDER6[best], ",".join(tl)
    full = known and un == 0
    inter = ("true" if (flips > 0 and swf == 0) else "false") if full else "n/a"
    name = {"U": "UNMEASURED", "T": "TIE", "A": "A", "B": "B"}[base]
    out = [head,
           "baseline=%s cells=%d measured=%d unmeasured=%d" % (name, len(grid), me, un),
           "grid_flips=%s flip_rate=%s" % ("n/a" if flips is None else "%d/%d" % (flips, me),
                                           red(flips, me) if (me and flips is not None) else "n/a"),
           "reversals=%s" % ("%d/%d" % (revs, me) if (base in "AB" and un == 0) else "n/a"),
           "sweep_flips=%s" % ("n/a" if swf is None else "%d/%d" % (swf, sum(t for _, t in sw))),
           "interaction=%s" % inter,
           "most_fragile=%s" % frag,
           "most_fragile_ties=%s" % ties]
    for i, d in enumerate(ORDER6):
        f, t, s = pr[i]
        a, n = sw[i]
        out.append("dim %s sweep=%s pairs=%d/%d skipped=%d pair_rate=%s" % (
            d, "n/a" if a is None else "%d/%d" % (a, n), f, t, s, red(f, t) if t else "n/a"))
    return out, len(grid)
