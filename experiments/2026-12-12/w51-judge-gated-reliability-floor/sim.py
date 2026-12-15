#!/usr/bin/env python3
"""Clean-room simulator for the w51 toy (ours, not the paper's formulas).

Item-fixed truth: item i has a fixed label y_i (P(y=1)=pi). The judge accepts one
attempt with probability Se if y=1 and 1-Sp if y=0. Sticky mixture: with
probability rho all K verdicts equal the first; otherwise they are i.i.d.
Rule "any": the cap-K gate accepts if any attempt is accepted.
Rule "all": the all-K retry rule accepts only if every attempt is accepted.
Usage: python3 -B sim.py SEED PI SE SP K RHO N N_GOLD K_CAL  (prints a case.json)
"""
import json
import random
import sys
from fractions import Fraction


def gate_rates(se, sp, K, rho=Fraction(0), rule="any"):
    """Closed-form (q1, q0) of the gate under the sticky mixture."""
    se, sp, rho = Fraction(se), Fraction(sp), Fraction(rho)
    if rule == "any":
        q1 = rho * se + (1 - rho) * (1 - (1 - se) ** K)
        q0 = rho * (1 - sp) + (1 - rho) * (1 - sp ** K)
    else:
        q1 = rho * se + (1 - rho) * se ** K
        q0 = rho * (1 - sp) + (1 - rho) * (1 - sp) ** K
    return q1, q0


def iid_baseline(se, sp, K):
    """iid baseline: per-attempt rates extrapolated to K as if retries were independent."""
    return gate_rates(se, sp, K, Fraction(0), "any")


def reported(pi, q1, q0):
    return pi * q1 + (1 - pi) * q0


def rogan_gladen(r, q1, q0):
    return (r - q0) / (q1 - q0)


def attempt_gate(rng, y, se, sp, K, rho, rule):
    """One item through K attempts, drawn attempt by attempt."""
    p = float(se) if y == 1 else float(1 - Fraction(sp))
    if rng.random() < float(rho):
        first = rng.random() < p
        seq = [first] * K
    else:
        seq = [rng.random() < p for _ in range(K)]
    return 1 if (any(seq) if rule == "any" else all(seq)) else 0


def simulate(rng, pi, se, sp, K, rho, N, n_gold, K_cal, design="random_subsample",
             rule="any", attested=True, j_floor="0.5", min_per_class=30, tol="0.05"):
    """Return (case_obj, true_pi). Gate verdicts use the closed-form rates per item."""
    q1, q0 = gate_rates(se, sp, K, rho, rule)
    c1, c0 = gate_rates(se, sp, K_cal, rho, rule)
    f1, f0, g1, g0, fpi = float(q1), float(q0), float(c1), float(c0), float(pi)
    ys = [1 if rng.random() < fpi else 0 for _ in range(N)]
    fs = [1 if rng.random() < (f1 if y else f0) else 0 for y in ys]
    if design == "random_subsample":
        idx = rng.sample(range(N), n_gold)
    else:
        pos = [i for i in range(N) if ys[i] == 1]
        neg = [i for i in range(N) if ys[i] == 0]
        h = n_gold // 2
        idx = rng.sample(pos, min(h, len(pos))) + rng.sample(neg, min(n_gold - h, len(neg)))
    pairs = []
    for i in idx:
        if K_cal == K:
            f = fs[i]
        else:
            f = 1 if rng.random() < (g1 if ys[i] else g0) else 0
        pairs.append([f, ys[i]])
    if not pairs:
        pairs = [[fs[0], ys[0]]]
    case = {"estimand": "item_fixed", "K": K, "gated": {"accepted": sum(fs), "n": N},
            "gold_design": design,
            "calibration": {"K_cal": K_cal, "judge_id": "toy-judge", "gold_source": "sim",
                            "calibrated_on": "2026-12-12",
                            "attested_random_or_stratified_from_gated": attested, "pairs": pairs},
            "j_floor": Fraction(j_floor), "min_per_class": min_per_class,
            "slip_tolerance": Fraction(tol), "on_expiry": "HOLD", "on_unmeasured": "HOLD"}
    return case, Fraction(sum(ys), N)


def to_json(case):
    def enc(o):
        if isinstance(o, Fraction):
            return "%s" % _dec(o)
        raise TypeError(type(o).__name__)
    text = json.dumps(case, sort_keys=True, default=enc)
    return text


def _dec(x):
    """Fraction with a 2^a 5^b denominator as a plain decimal string."""
    s = 0
    while (x * 10 ** s).denominator != 1:
        s += 1
        if s > 40:
            raise ValueError("not a terminating decimal")
    v = x * 10 ** s
    t = str(abs(v.numerator)).rjust(s + 1, "0")
    out = t[:-s] + "." + t[-s:] if s else t
    return ("-" if v < 0 else "") + out


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) != 9:
        sys.stderr.write("usage: sim.py SEED PI SE SP K RHO N N_GOLD K_CAL\n")
        sys.exit(2)
    rng = random.Random(int(a[0]))
    case, _ = simulate(rng, Fraction(a[1]), Fraction(a[2]), Fraction(a[3]), int(a[4]), Fraction(a[5]),
                       int(a[6]), int(a[7]), int(a[8]))
    text = to_json(case)
    for k in ("j_floor", "slip_tolerance"):
        text = text.replace('"%s": "%s"' % (k, _dec(case[k])), '"%s": %s' % (k, _dec(case[k])))
    sys.stdout.write(text + "\n")
