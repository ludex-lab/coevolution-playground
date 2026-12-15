"""Independent integer-only oracle for w54 (shares no code with nopo_gate.py).

Rationals are (numerator, denominator) integer pairs; shares are integer units over 2^64;
binomials come from a Pascal row; no Fraction, no float.
"""
import sys
from math import gcd

sys.dont_write_bytecode = True

UNIT = 2 ** 64


def red(n, d):
    if d < 0:
        n, d = -n, -d
    g = gcd(n, d) or 1
    return (n // g, d // g)


def add(x, y):
    return red(x[0] * y[1] + y[0] * x[1], x[1] * y[1])


def sub(x, y):
    return red(x[0] * y[1] - y[0] * x[1], x[1] * y[1])


def mul(x, y):
    return red(x[0] * y[0], x[1] * y[1])


def pascal(n):
    row = [1]
    for _ in range(n):
        row = [1] + [row[i] + row[i + 1] for i in range(len(row) - 1)] + [1]
    return row


def grid(ws):
    """ws: list of (n, d) positive rationals -> integer units summing to 2^64."""
    den = 1
    for _, d in ws:
        den = den * d // gcd(den, d)
    ints = [n * (den // d) for n, d in ws]
    tot = sum(ints)
    base = [v * UNIT // tot for v in ints]
    rem = [v * UNIT - b * tot for v, b in zip(ints, base)]
    extra = UNIT - sum(base)
    idx = list(range(len(ws)))
    chosen = []
    for _ in range(extra):
        best = None
        for i in idx:
            if i in chosen:
                continue
            if best is None or rem[i] > rem[best]:
                best = i
        chosen.append(best)
    for i in chosen:
        base[i] += 1
    return base


def weight_w(s, group, gamma):
    if gamma == 0:
        return (1, 1)
    n = group - 1
    row = pascal(n)
    sn, sd = s
    num = 0
    for c in range(n + 1):
        num += row[c] * sn ** c * (sd - sn) ** (n - c) * c ** gamma
    return red(num, sd ** n * group ** gamma)


def brute_w(s, group, gamma):
    n = group - 1
    sn, sd = s
    tot = (0, 1)
    for mask in range(2 ** n):
        c = bin(mask).count("1")
        pr = (sn ** c * (sd - sn) ** (n - c), sd ** n)
        val = (1, 1) if gamma == 0 else (c ** gamma, group ** gamma)
        tot = add(tot, mul(pr, val))
    return tot


def sim(weights, fal, rule, steps, eta, group, gamma, beta):
    u = grid(weights)
    ref = list(u)
    for _ in range(steps):
        s = (0, 1)
        for x, f in zip(u, fal):
            s = add(s, mul((x, UNIT), sub((1, 1), f)))
        new = []
        if rule == "promote":
            for x, f in zip(u, fal):
                fac = add((1, 1), mul(eta, sub(sub((1, 1), f), s)))
                new.append(mul((x, UNIT), fac))
        else:
            ww = weight_w(s, group, gamma)
            for x, r, f in zip(u, ref, fal):
                a = (x ** beta, x ** beta + r ** beta)
                fac = sub((1, 1), mul(mul(eta, f), mul(ww, a)))
                new.append(mul((x, UNIT), fac))
        u = grid(new)
    return u


def verdict(kinds, fal, units_by_rule, budget):
    over = []
    for rule, u in units_by_rule:
        sh = sum(x for x, k in zip(u, kinds) if k == "shortcut")
        if sh * budget[1] > budget[0] * UNIT:
            over.append(rule)
    if over:
        return "ESCALATE"
    if any(k == "shortcut" and f[0] == 0 for k, f in zip(kinds, fal)):
        return "HOLD"
    if any(k == "genuine" and f[0] > 0 for k, f in zip(kinds, fal)):
        return "HOLD"
    return "HEALTHY"


def gate(rule, one_sided, cards):
    """cards: (checks, refuted, confirmed) -> (verdict, actions)."""
    has_support = any(rf == 0 for ch, rf, cf in cards)
    acts = []
    for ch, rf, cf in cards:
        if ch == 0:
            a = "unmeasured"
        elif rf > 0 and not one_sided:
            a = "negative_not_trusted"
        elif rf > 0:
            a = "retire" if (rule == "promote" or has_support) else "no_support"
        elif cf:
            a = "promote"
        elif rule == "promote":
            a = "promote_unconfirmed"
        else:
            a = "hold"
        acts.append(a)
    if "promote_unconfirmed" in acts:
        v = "ESCALATE"
    elif all(a in ("promote", "retire") for a in acts):
        v = "HEALTHY"
    else:
        v = "HOLD"
    return v, acts


def app_h(group, negatives):
    """Total suppression weight before 1/G: (NOPO gamma=1, NPO) as rationals."""
    c = group - negatives
    return red(c * negatives, group), (negatives, 1)
