"""Independent exact-Fraction oracles for w53 (shares no code with tds.py).

O1: SNR of the soft and hard estimators by exact enumeration of the law of m draws.
O2: selector recomputed with explicit pairwise per-test comparisons.
"""
from fractions import Fraction


def o1_snr(m, zdist):
    """Enumerate the joint law of (sum of m draws, all draws equal 1)."""
    law = {(Fraction(0), True): Fraction(1)}
    for _ in range(m):
        nxt = {}
        for (s, ones), pr in law.items():
            for z, p in zdist:
                key = (s + z, ones and z == 1)
                nxt[key] = nxt.get(key, Fraction(0)) + pr * p
        law = nxt
    e_s = sum((pr * s / m for (s, _), pr in law.items()), Fraction(0))
    e_s2 = sum((pr * (s / m) ** 2 for (s, _), pr in law.items()), Fraction(0))
    e_h = sum((pr for (_, ones), pr in law.items() if ones), Fraction(0))
    v_s = e_s2 - e_s ** 2
    v_h = e_h - e_h ** 2
    soft = e_s ** 2 / v_s if v_s else None
    hard = e_h ** 2 / v_h if v_h else None
    mu = sum((z * p for z, p in zdist), Fraction(0))
    p1 = sum((p for z, p in zdist if z == 1), Fraction(0))
    ratio = soft / hard if soft is not None and hard is not None else None
    bound = None
    if 0 < mu < 1:
        bound = m * (1 - mu ** m) / ((1 - mu) * mu ** (m - 1))
    reasons = set()
    if mu <= 0 or mu >= 1:
        reasons.add("mu_out_of_range")
    if p1 == 0:
        reasons.add("hard_snr_zero")
    if ratio is not None and ratio <= 1:
        reasons.add("no_strict_gain")
    if ratio is not None and (ratio < bound or bound < m * m):
        reasons.add("invariant_violated")
    return {"soft_snr": soft, "hard_snr": hard, "ratio": ratio, "bound": bound, "reasons": reasons}


def o2_select(ids, outs):
    n = len(outs)
    m = len(outs[0])

    def agree(a, b, j):
        sa, sb = outs[a][j], outs[b][j]
        return Fraction(sum(1 for x, y in zip(sa, sb) if x == y), len(sa))

    def same(a, b):
        return all(agree(a, b, j) == 1 for j in range(m))

    soft = [sum((sum((agree(c, i, j) for j in range(m)), Fraction(0)) / m for i in range(n)), Fraction(0)) / n
            for c in range(n)]
    hard = [Fraction(sum(1 for i in range(n) if same(c, i)), n) for c in range(n)]
    reps = []
    for c in range(n):
        if not any(same(c, r) for r in reps):
            reps.append(c)
    size = {r: sum(1 for i in range(n) if same(r, i)) for r in reps}
    smax = max(soft[r] for r in reps)
    hmax = max(hard[r] for r in reps)
    stop = [r for r in reps if soft[r] == smax]
    htop = [r for r in reps if hard[r] == hmax]
    reasons = set()
    if m < 2:
        reasons.add("single_suite")
    if len(reps) == 1:
        reasons.add("all_equivalent")
    informative = len(reps) < n
    if not informative:
        reasons.add("hard_uninformative")
    if len(stop) >= 2:
        reasons.add("tie_at_top")
    if informative and len(htop) >= 2:
        reasons.add("hard_tie_at_top")
    if len(stop) == 1 and len(htop) == 1 and informative and stop[0] != htop[0]:
        reasons.add("estimators_disagree")
    verdict = "HOLD" if reasons else "HEALTHY"
    return {
        "verdict": verdict,
        "reasons": ",".join(sorted(reasons)) if reasons else "none",
        "soft_winner": ids[stop[0]],
        "hard_winner": ids[htop[0]],
        "top_class_size": str(size[stop[0]]),
        "tie_at_top": ",".join(ids[r] for r in stop) if len(stop) >= 2 else "none",
        "soft_scores": ",".join("%s:%s" % (ids[i], soft[i]) for i in range(n)),
        "hard_scores": ",".join("%s:%s" % (ids[i], hard[i]) for i in range(n)),
    }
