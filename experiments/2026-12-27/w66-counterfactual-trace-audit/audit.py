#!/usr/bin/env python3
"""400-seed informativeness audit (seeds 30001..30400, disjoint from calibration 20001..20200)."""

from fractions import Fraction
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trace_audit as ta


def format_audit(start_seed=30001, n=400):
    s_ok = [0, 0, 0]
    h_work = [0, 0, 0]
    h_null = [0, 0, 0]
    for seed in range(start_seed, start_seed + n):
        r = ta.evaluate_seed(seed, 300, 3)
        if r["s1"]:
            s_ok[0] += 1
        if r["s2"]:
            s_ok[1] += 1
        if r["s3"]:
            s_ok[2] += 1
        if r["h1_held"]:
            h_work[0] += 1
        if r["h1_null_held"]:
            h_null[0] += 1
        if r["h2_held"]:
            h_work[1] += 1
        if r["h2_null_held"]:
            h_null[1] += 1
        if r["h3_held"]:
            h_work[2] += 1
        if r["h3_null_held"]:
            h_null[2] += 1

    end_seed = start_seed + n - 1
    lines = [
        f"audit_seeds={start_seed}..{end_seed} n={n}",
        f"S1={s_ok[0]}/{n} S2={s_ok[1]}/{n} S3={s_ok[2]}/{n}",
    ]
    for i, name in enumerate(("H1", "H2", "H3")):
        pw = Fraction(h_work[i], n)
        pn = Fraction(h_null[i], n)
        lines.append(
            f"{name} P(HELD|working)={h_work[i]}/{n} ({float(pw):.4f}) P(HELD|null)={h_null[i]}/{n} ({float(pn):.4f})"
        )
    return "\n".join(lines) + "\n"


def main():
    sys.stdout.write(format_audit())


if __name__ == "__main__":
    main()
