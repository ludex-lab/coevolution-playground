"""Monte Carlo audit of preregistered hypotheses over seeds that are not the run seed.

Usage: python3 -I -B audit_prerun.py
Prints, for each hypothesis, the fraction of audit seeds on which it holds, plus the
distribution of the metrics behind the uncertain hypotheses.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import hashlib

from evaluate import hypotheses, metrics
from gen_records import generate

AUDIT_SEED_FIRST = 20001
AUDIT_SEED_COUNT = 4000
RUN_SEED = int(hashlib.sha256(b"mb-2026-12-23/check-then-abstain-not-repair").hexdigest()[:8], 16)


def quantile(sorted_vals, q):
    if not sorted_vals:
        return None
    idx = min(len(sorted_vals) - 1, max(0, int(round(q * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


def audit():
    seeds = list(range(AUDIT_SEED_FIRST, AUDIT_SEED_FIRST + AUDIT_SEED_COUNT))
    if RUN_SEED in seeds:
        raise RuntimeError("run seed must not be an audit seed")
    counts = {}
    joint = 0
    series = {"H1": [], "H2": [], "H3": []}
    for s in seeds:
        m = metrics(generate(s))
        verdicts = hypotheses(m)
        for k, v in verdicts.items():
            counts[k] = counts.get(k, 0) + (v == "HELD")
        joint += all(v == "HELD" for v in verdicts.values())
        series["H1"].append(m["forced_repair"]["fabrication_rate_flagged"]["rate"])
        series["H2"].append(m["provenance_gate"]["correct_recovery_rate_flagged_extraction_error"]["rate"])
        series["H3"].append(m["provenance_gate"]["truth_accuracy_on_emitted"]["rate"]
                            - m["abstain"]["truth_accuracy_on_emitted"]["rate"])
    n = len(seeds)
    dist = {}
    for k, vals in series.items():
        sv = sorted(vals)
        dist[k] = {
            "mean": sum(sv) / n,
            "q05": quantile(sv, 0.05),
            "q25": quantile(sv, 0.25),
            "q50": quantile(sv, 0.50),
            "q75": quantile(sv, 0.75),
            "q95": quantile(sv, 0.95),
        }
    return n, {k: counts[k] / n for k in sorted(counts)}, joint / n, dist


def main():
    n, probs, joint, dist = audit()
    print("audit seeds: %d..%d (n=%d), run seed %d excluded" % (
        AUDIT_SEED_FIRST, AUDIT_SEED_FIRST + n - 1, n, RUN_SEED))
    for k, v in probs.items():
        print("%s pre-run probability of HELD: %.4f" % (k, v))
    print("all five HELD: %.4f" % joint)
    for k in sorted(dist):
        d = dist[k]
        print("%s statistic: mean %.4f q05 %.4f q25 %.4f q50 %.4f q75 %.4f q95 %.4f" % (
            k, d["mean"], d["q05"], d["q25"], d["q50"], d["q75"], d["q95"]))


if __name__ == "__main__":
    main()
