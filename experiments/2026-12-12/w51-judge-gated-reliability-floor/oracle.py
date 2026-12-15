#!/usr/bin/env python3
"""Independent oracle for the w51 toy. Shares no code with reliability_floor.py or sim.py.

(a) enumerate all 2^K verdict sequences under the sticky mixture;
(b) recount the gold pairs and re-derive every verdict reason from scratch.
"""
from collections import Counter
from fractions import Fraction as Q
from itertools import product

ZZ = Q(2401, 625)  # 1.96 squared


def enumerate_gate(se, sp, K, rho=Q(0), rule="any"):
    se, sp, rho = Q(se), Q(sp), Q(rho)
    out = []
    for p in (se, 1 - sp):
        iid = Q(0)
        for seq in product((0, 1), repeat=K):
            w = Q(1)
            for s in seq:
                w *= p if s else 1 - p
            hit = any(seq) if rule == "any" else all(seq)
            if hit:
                iid += w
        out.append(rho * p + (1 - rho) * iid)
    return out[0], out[1]


def adj_var(succ, tot):
    m = tot + ZZ
    p = (succ + ZZ / 2) / m
    return p * (1 - p) / m


def beyond(gap, var):
    """gap strictly greater than 1.96*sqrt(var)."""
    return gap > 0 and gap * gap * 625 > 2401 * var


def atleast(gap, var):
    return gap >= 0 and gap * gap * 625 >= 2401 * var


def reasons(case):
    """case: validated dict as produced by the gate's validate(). Returns (verdict, sorted codes)."""
    tally = Counter((f, y) for f, y in case["pairs"])
    pos = tally[(1, 1)] + tally[(0, 1)]
    neg = tally[(1, 0)] + tally[(0, 0)]
    tp, fp = tally[(1, 1)], tally[(1, 0)]
    tot = pos + neg
    rate = Q(case["accepted"]) / case["n"]
    codes = {}
    if pos * neg == 0:
        codes["gold_class_empty"] = "HOLD"
    if any(0 < k < case["min_per_class"] for k in (pos, neg)):
        codes["gold_too_small"] = "HOLD"
    if case["K"] != case["K_cal"]:
        codes["calibration_not_at_gate_K"] = "HOLD"
    if case["attested"] is not True:
        codes["calibration_unattested"] = "HOLD"
    ok_floor = False
    if pos and neg:
        a, b = Q(tp, pos), Q(fp, neg)
        jj = a - b
        vj = adj_var(tp, pos) + adj_var(fp, neg)
        ok_floor = atleast(jj - case["j_floor"], vj)
        if jj == 0:
            codes["uninformative_gate"] = "HOLD"
        elif jj < 0:
            codes["inverted_gate" if beyond(-jj, vj) else "j_sign_unresolved"] = "ESCALATE" if beyond(-jj, vj) else "HOLD"
        elif not ok_floor:
            codes["below_reliability_floor"] = "HOLD"
    gm = Q(pos, tot)
    gv = adj_var(pos, tot)
    rnd = case["design"] == "random_subsample"
    if rnd:
        fm = Q(tp + fp, tot)
        vf = fm - fm * fm
        if vf == 0:
            w = Q(0)
        else:
            w = (Q(tp, tot) - fm * gm) / ((1 + Q(tot) / case["n"]) * vf)
            w = Q(0) if w < 0 else (Q(1) if w > 1 else w)
        th = gm + w * (rate - fm)
        if not 0 <= th <= 1:
            codes["clipped_estimate"] = "HOLD"
    pick = None
    rg_out = False
    if pos >= case["min_per_class"] and neg >= case["min_per_class"] and case["K"] == case["K_cal"] and ok_floor:
        est = (rate - b) / jj
        e = Q(0) if est < 0 else (Q(1) if est > 1 else est)
        v = (adj_var(case["accepted"], case["n"]) + (1 - e) ** 2 * adj_var(fp, neg) + e ** 2 * adj_var(tp, pos)) / jj ** 2
        if v < gv:
            rg_out = True
            if est < 0 or est > 1:
                codes["clipped_estimate"] = "HOLD"
            else:
                pick = (est, v)
        else:
            codes["rg_not_more_precise"] = "HOLD"
    if not rg_out and not rnd:
        codes["no_unbiased_fallback"] = "HOLD"
    if not rg_out and rnd:
        pick = (gm, gv)
    if pick is not None:
        gap = abs(rate - pick[0])
        tol = case["tol"]
        if not atleast(tol - gap, pick[1]):
            if beyond(gap - tol, pick[1]):
                if rg_out:
                    codes["reported_rate_biased"] = "ESCALATE"
                else:
                    codes["gold_mean_disagrees"] = "HOLD"
            else:
                codes["slip_inconclusive"] = "HOLD"
    if not codes:
        return "HEALTHY", []
    top = "ESCALATE" if "ESCALATE" in codes.values() else "HOLD"
    return top, sorted(codes)
