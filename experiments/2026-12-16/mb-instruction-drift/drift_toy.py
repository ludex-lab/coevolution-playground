#!/usr/bin/env python3
"""mb-instruction-drift: stdlib toy of exposure vs impact of instruction drift across scripted handoffs.

Synthetic task specs (sets of typed constraints) go through a scripted 3-4 hop handoff chain.
Each hop applies per-type drift transforms. Exposure = how often each change type occurs.
Impact of a type = mean over constraints whose final drifted state is that type of
    (score after matched repair - score after control repair),
where the matched repair restores the one drifted constraint and the control
repair restores one random other drifted constraint of the same final spec.

Usage:
  python3 -B drift_toy.py            # print results.json to stdout
  python3 -B drift_toy.py --write    # write results.json next to this file
"""
import json
import os
import random
import sys

sys.dont_write_bytecode = True

CHANGE_TYPES = ["drop", "paraphrase_weaken", "number_change", "scope_widen"]

# Constraint kinds and the change types each kind can receive.
KINDS = {
    "hard_limit": ["drop", "number_change"],
    "budget": ["drop", "number_change"],
    "scope": ["drop", "scope_widen"],
    "soft_pref": ["drop", "paraphrase_weaken"],
}
SPEC_LAYOUT = ["hard_limit", "hard_limit", "budget", "budget", "scope", "scope",
               "soft_pref", "soft_pref", "soft_pref"]

# Executor penalty (score points lost) for a constraint left in a drifted state.
# Hard limits carry a large penalty; soft preferences carry a small one.
PENALTY = {
    ("hard_limit", "drop"): 30,
    ("hard_limit", "number_change"): 24,
    ("budget", "drop"): 18,
    ("budget", "number_change"): 14,
    ("scope", "drop"): 12,
    ("scope", "scope_widen"): 8,
    ("soft_pref", "drop"): 3,
    ("soft_pref", "paraphrase_weaken"): 1,
}
BASE_SCORE = 100

N_SPECS = 300
SEED = 20261216

# Preset settings, fixed before any run (see README, preregistration).
PRESETS = {
    "S1_balanced_3hop": {
        "hops": 3,
        "rates": {"drop": 0.06, "paraphrase_weaken": 0.10, "number_change": 0.08, "scope_widen": 0.10},
    },
    "S2_paraphrase_heavy_4hop": {
        "hops": 4,
        "rates": {"drop": 0.03, "paraphrase_weaken": 0.30, "number_change": 0.05, "scope_widen": 0.08},
    },
    "S3_drop_heavy_3hop": {
        "hops": 3,
        "rates": {"drop": 0.15, "paraphrase_weaken": 0.08, "number_change": 0.05, "scope_widen": 0.06},
    },
    "S4_scope_heavy_4hop": {
        "hops": 4,
        "rates": {"drop": 0.04, "paraphrase_weaken": 0.10, "number_change": 0.06, "scope_widen": 0.28},
    },
    "S5_number_heavy_4hop": {
        "hops": 4,
        "rates": {"drop": 0.04, "paraphrase_weaken": 0.12, "number_change": 0.20, "scope_widen": 0.06},
    },
}


def make_spec():
    """Original spec: list of constraints, each {'kind', 'state'} with state None when intact."""
    return [{"kind": k, "state": None} for k in SPEC_LAYOUT]


def score(spec):
    """Executor score: BASE_SCORE minus the penalty of every drifted constraint."""
    s = BASE_SCORE
    for c in spec:
        if c["state"] is not None:
            s -= PENALTY[(c["kind"], c["state"])]
    return s


def handoff_chain(spec, hops, rates, rng):
    """Apply hops of drift. Returns (final_spec, events).

    Each hop, every constraint that is not yet dropped is eligible for at most one change,
    drawn from the change types its kind can receive. A dropped constraint stays dropped.
    Each event records (constraint_index, change_type, hop).
    """
    cur = [dict(c) for c in spec]
    events = []
    for hop in range(hops):
        for i, c in enumerate(cur):
            if c["state"] == "drop":
                continue
            options = KINDS[c["kind"]]
            r = rng.random()
            acc = 0.0
            chosen = None
            for t in options:
                acc += rates[t]
                if r < acc:
                    chosen = t
                    break
            if chosen is None:
                continue
            if c["state"] == chosen:
                continue  # same change again: no new drift
            c["state"] = chosen
            events.append((i, chosen, hop))
    return cur, events


def restore(spec, original, idx):
    out = [dict(c) for c in spec]
    out[idx] = dict(original[idx])
    return out


def measure_constraints(original, final, rng):
    """One record per constraint that is drifted in the final spec, typed by its final state.

    matched repair: restore this one constraint to its original form.
    control repair: restore one other drifted constraint of the same final spec, chosen
    uniformly at random; if there is none, the control restores nothing.
    impact = (matched - drifted) - (control - drifted) = matched - control.
    """
    drifted_idx = [i for i, c in enumerate(final) if c["state"] is not None]
    base = score(final)
    recs = []
    for i in drifted_idx:
        matched = score(restore(final, original, i))
        others = [j for j in drifted_idx if j != i]
        if others:
            j = others[rng.randrange(len(others))]
            control = score(restore(final, original, j))
        else:
            j = None
            control = base
        recs.append({
            "type": final[i]["state"],
            "constraint": i,
            "drifted": base,
            "matched": matched,
            "control": control,
            "control_idx": j,
            "impact": matched - control,
        })
    return recs


def rank(values):
    """Competition rank, 1 = largest. Ties share the best rank."""
    out = {}
    for k, v in values.items():
        out[k] = 1 + sum(1 for w in values.values() if w > v)
    return out


def top_set(values):
    m = max(values.values())
    return sorted(k for k, v in values.items() if v == m)


def run_setting(name, preset, seed):
    rng = random.Random("%s:%s" % (seed, name))
    exposure = {t: 0 for t in CHANGE_TYPES}
    impacts = {t: [] for t in CHANGE_TYPES}
    matched_gain = {t: [] for t in CHANGE_TYPES}
    control_gain = {t: [] for t in CHANGE_TYPES}
    drifted_scores = []
    orig_scores = []
    for _ in range(N_SPECS):
        original = make_spec()
        final, events = handoff_chain(original, preset["hops"], preset["rates"], rng)
        for (_, t, _) in events:
            exposure[t] += 1
        orig_scores.append(score(original))
        drifted_scores.append(score(final))
        for rec in measure_constraints(original, final, rng):
            t = rec["type"]
            impacts[t].append(rec["impact"])
            matched_gain[t].append(rec["matched"] - rec["drifted"])
            control_gain[t].append(rec["control"] - rec["drifted"])

    def mean(xs):
        return round(sum(xs) / len(xs), 4) if xs else None

    impact_mean = {t: mean(impacts[t]) for t in CHANGE_TYPES}
    exp_rank = rank(exposure)
    imp_for_rank = {t: (impact_mean[t] if impact_mean[t] is not None else float("-inf")) for t in CHANGE_TYPES}
    imp_rank = rank(imp_for_rank)
    exp_top = top_set(exposure)
    imp_top = top_set(imp_for_rank)
    return {
        "setting": name,
        "hops": preset["hops"],
        "rates": preset["rates"],
        "n_specs": N_SPECS,
        "exposure_events": exposure,
        "measured_constraints": {t: len(impacts[t]) for t in CHANGE_TYPES},
        "impact_mean": impact_mean,
        "matched_gain_mean": {t: mean(matched_gain[t]) for t in CHANGE_TYPES},
        "control_gain_mean": {t: mean(control_gain[t]) for t in CHANGE_TYPES},
        "exposure_rank": exp_rank,
        "impact_rank": imp_rank,
        "exposure_top": exp_top,
        "impact_top": imp_top,
        "tops_differ": exp_top != imp_top,
        "mean_original_score": mean(orig_scores),
        "mean_drifted_score": mean(drifted_scores),
    }


def run_all(seed=SEED):
    settings = [run_setting(n, p, seed) for n, p in PRESETS.items()]
    k = sum(1 for s in settings if s["tops_differ"])
    n = len(settings)
    return {
        "experiment": "mb-instruction-drift",
        "seed": seed,
        "n_specs_per_setting": N_SPECS,
        "change_types": CHANGE_TYPES,
        "settings": settings,
        "settings_where_tops_differ": k,
        "n_settings": n,
        "hypothesis_rule": "supported if exposure_top != impact_top in at least one preset setting",
        "hypothesis_result": "supported" if k >= 1 else "not supported",
    }


def main(argv):
    res = run_all()
    text = json.dumps(res, indent=2, sort_keys=True) + "\n"
    if "--write" in argv:
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "results.json"), "w", encoding="utf-8") as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
