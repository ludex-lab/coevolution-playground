#!/usr/bin/env python3
"""Seeded stress corpus (random.Random(5151), 3,200 regimes) for the w51 gate.

Truth is the realised share of true successes among the N gated items (item_fixed).
Falsely HEALTHY = verdict HEALTHY while |r - truth| > slip_tolerance.
Every regime is also checked against the independent oracle.
"""
import os
import random
import sys
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oracle  # noqa: E402
import reliability_floor as gate  # noqa: E402
import sim  # noqa: E402

SEED = 5151
REGIMES = 3200
REASONS = ("HEALTHY", "below_reliability_floor", "calibration_not_at_gate_K", "calibration_unattested",
           "clipped_estimate", "gold_class_empty", "gold_mean_disagrees", "gold_too_small", "inverted_gate",
           "j_sign_unresolved", "no_unbiased_fallback", "reported_rate_biased", "rg_not_more_precise",
           "slip_inconclusive", "uninformative_gate")


def draw(rng):
    u = rng.random()
    K = rng.choice((1, 2, 3, 5))
    rho = rng.choice((Fraction(0), Fraction(1, 2), Fraction(9, 10)))
    rule = "all" if rng.random() < 0.1 else "any"
    N = rng.choice((400, 1000, 2000))
    n_gold = min(rng.choice((40, 100, 200, 400)), N // 2)
    design = "class_stratified" if rng.random() < 0.5 else "random_subsample"
    K_cal = K if rng.random() < 0.92 else rng.choice([k for k in (1, 2, 3, 5) if k != K])
    attested = rng.random() < 0.95
    pi = Fraction(rng.randint(5, 95), 100)
    se = Fraction(rng.randint(30, 100), 100)
    sp = Fraction(rng.randint(0, 100), 100)
    if u < 0.20:  # strong judge, one attempt, many labels
        se, sp, K, K_cal, rule = Fraction(rng.randint(90, 100), 100), Fraction(rng.randint(85, 100), 100), 1, 1, "any"
        N, n_gold = 2000, 400
    elif u < 0.27:  # extreme prevalence, stratified gold
        pi = rng.choice((Fraction(1, 100), Fraction(99, 100)))
        se, sp = Fraction(rng.randint(90, 100), 100), Fraction(rng.randint(90, 100), 100)
        K, K_cal, rule, N, n_gold, design = 1, 1, "any", 5000, 400, "class_stratified"
    elif u < 0.30:  # tiny random gold at extreme prevalence: empty classes
        pi = rng.choice((Fraction(1, 100), Fraction(99, 100)))
        n_gold, design = 40, "random_subsample"
    elif u < 0.38:  # lenient retries: inflated rate, strong J, stratified gold
        se, sp = Fraction(rng.randint(95, 100), 100), Fraction(rng.randint(85, 92), 100)
        K, K_cal, rule, N, n_gold, design, rho = 3, 3, "any", 5000, 400, "class_stratified", Fraction(0)
    elif u < 0.44:  # gate saturates: q0 and q1 near 1
        sp, K, se, n_gold = Fraction(rng.randint(0, 15), 100), 5, Fraction(rng.randint(50, 100), 100), 40
        K_cal = K
    return dict(prev=pi, se=se, sp=sp, K=K, rho=rho, rule=rule, N=N, n_gold=n_gold, design=design,
                K_cal=K_cal, attested=attested)


def run(regimes=REGIMES):
    rng = random.Random(SEED)
    cover = dict((k, 0) for k in REASONS)
    verdicts = {}
    healthy = false_healthy = disagree = 0
    for _ in range(regimes):
        g = draw(rng)
        case, truth = sim.simulate(rng, g["prev"], g["se"], g["sp"], g["K"], g["rho"], g["N"], g["n_gold"],
                                   g["K_cal"], g["design"], g["rule"], g["attested"])
        c = gate.validate(case)
        F, L = gate.evaluate(c)
        codes = sorted(set(f[1] for f in F))
        v = L[-1].split(" ")[1]
        verdicts[v] = verdicts.get(v, 0) + 1
        if not F:
            cover["HEALTHY"] += 1
            healthy += 1
            r = Fraction(c["accepted"], c["n"])
            if abs(r - truth) > c["tol"]:
                false_healthy += 1
        for k in codes:
            cover[k] += 1
        if oracle.reasons(c) != (v, codes):
            disagree += 1
    return dict(regimes=regimes, cover=cover, verdicts=verdicts, healthy=healthy,
                false_healthy=false_healthy, disagree=disagree)


def report(s):
    out = ["corpus seed=%d regimes=%d" % (SEED, s["regimes"])]
    out.append("verdicts " + " ".join("%s=%d" % (k, s["verdicts"][k]) for k in sorted(s["verdicts"])))
    for k in REASONS:
        out.append("coverage %s=%d" % (k, s["cover"][k]))
    share = Fraction(s["false_healthy"], s["healthy"]) if s["healthy"] else Fraction(0)
    out.append("falsely_HEALTHY=%d of HEALTHY=%d share=%s (unit: share of HEALTHY; bound < 0.010000)"
               % (s["false_healthy"], s["healthy"], gate.fmt(share)))
    out.append("oracle_disagreements=%d" % s["disagree"])
    ok = (s["regimes"] >= 3000 and min(s["cover"].values()) >= 20 and share < Fraction(1, 100)
          and s["disagree"] == 0 and s["healthy"] > 0)
    out.append("corpus %s" % ("OK" if ok else "FAILED"))
    return ok, "\n".join(out) + "\n"


if __name__ == "__main__":
    ok, text = report(run())
    sys.stdout.write(text)
    sys.exit(0 if ok else 1)
