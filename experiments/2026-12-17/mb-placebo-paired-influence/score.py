"""Scorer for the placebo-paired influence toy (stdlib only).

Reads exactly one file, the observation file named on the command line, and writes estimates to stdout.
It never opens the seed file or the hidden penalty table: the influence of each type is estimated only from the
paired difference (targeted edit minus matched control edit) of the same case.

Usage: PYTHONSAFEPATH=1 python3 -B score.py OBSERVATIONS.jsonl > estimates.json
"""
import json, math, random, sys
sys.dont_write_bytecode = True

BOOT_SEED = 8112026
BOOT_REPS = 2000

def load(path):
    pairs = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            r = json.loads(line)
            key = (r["setting"], r["type"], r["case"])
            pairs.setdefault(key, {})[r["arm"]] = r["edited"] - r["base"]
    by = {}
    for (s, t, i), arms in pairs.items():
        if set(arms) != {"targeted", "control_edit"}:
            raise SystemExit("unpaired observation")
        by.setdefault(s, {}).setdefault(t, []).append(arms["targeted"] - arms["control_edit"])
    return by

def mean(xs):
    return sum(xs) / len(xs)

def boot_ci(xs, rng):
    n = len(xs)
    ms = []
    for _ in range(BOOT_REPS):
        ms.append(mean([xs[rng.randrange(n)] for _ in range(n)]))
    ms.sort()
    lo = ms[int(math.floor(0.025 * BOOT_REPS))]
    hi = ms[int(math.ceil(0.975 * BOOT_REPS)) - 1]
    return lo, hi

def estimate(by, control_type, content_types):
    out = {}
    for s in sorted(by):
        rng = random.Random(BOOT_SEED + int(s[1:]))
        est = {}
        for t in sorted(by[s]):
            xs = by[s][t]
            lo, hi = boot_ci(xs, rng)
            est[t] = {"n": len(xs), "influence": round(mean(xs), 6), "ci_low": round(lo, 6), "ci_high": round(hi, 6)}
        best = max(est[t]["influence"] for t in content_types)
        tops = [t for t in content_types if est[t]["influence"] == best]
        c = est[control_type]
        out[s] = {"types": est, "recovered_top": tops[0] if len(tops) == 1 else None,
                  "control_covers_zero": c["ci_low"] <= 0.0 <= c["ci_high"]}
    return out

def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: score.py OBSERVATIONS.jsonl")
    by = load(sys.argv[1])
    types = sorted({t for s in by.values() for t in s})
    control_type = "placebo_marker"
    content_types = [t for t in types if t != control_type]
    res = estimate(by, control_type, content_types)
    json.dump({"settings": res}, sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")

if __name__ == "__main__":
    main()
