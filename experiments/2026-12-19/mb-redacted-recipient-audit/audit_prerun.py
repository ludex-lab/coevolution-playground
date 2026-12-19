"""Monte Carlo audit of preregistered hypotheses over seeds that are not the run seed.

Usage: python3 -B audit_prerun.py
Prints, for each hypothesis, the fraction of audit seeds on which it holds.
"""
import gen_logs
from evaluate import metrics, hypotheses

AUDIT_SEED_FIRST = 10001
AUDIT_SEED_COUNT = 4000
RUN_SEED = 1027610196


def audit():
    seeds = list(range(AUDIT_SEED_FIRST, AUDIT_SEED_FIRST + AUDIT_SEED_COUNT))
    if RUN_SEED in seeds:
        raise RuntimeError("run seed must not be an audit seed")
    counts = {}
    joint = 0
    for s in seeds:
        verdicts = hypotheses(metrics(gen_logs.generate(s)))
        for k, v in verdicts.items():
            counts[k] = counts.get(k, 0) + (v == "HELD")
        joint += all(v == "HELD" for v in verdicts.values())
    n = len(seeds)
    return n, {k: counts[k] / n for k in sorted(counts)}, joint / n


def main():
    n, probs, joint = audit()
    print("audit seeds: %d..%d (n=%d), run seed %d excluded" % (
        AUDIT_SEED_FIRST, AUDIT_SEED_FIRST + n - 1, n, RUN_SEED))
    for k, v in probs.items():
        print("%s pre-run probability of HELD: %.4f" % (k, v))
    print("all five HELD: %.4f" % joint)


if __name__ == "__main__":
    main()
