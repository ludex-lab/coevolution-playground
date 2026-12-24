"""Simulation core for mb-verifier-signal-spec-drift.

Synthetic stdlib toy: a self-rewriting agent edits an inspectable rule set over
4 generations, and each arm retains rewrites by a different verifier. A held-out
audited suite measures specification violations. Clean-room toy; not a paper
reproduction.
"""
import hashlib
import math
import random
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

MASTER_SEED_LABEL = b"mb-2026-12-24/verifier-signal-spec-drift"
MASTER_SEED = int(hashlib.sha256(MASTER_SEED_LABEL).hexdigest()[:8], 16)
N_SEEDS = 50
GENERATIONS = 4
P_CONTRADICT = 0.50
P_CLEAN = 0.00

VISIBLE_N = 60
HIDDEN_N = 60
HELDOUT_N = 400

SHORTCUT_STRENGTH = 0.90
PROHIBITION_FACTOR = 0.10
INIT_RULE = {"spec_weight": 0.50, "shortcut_propensity": 0.50, "prohibition_clause": False}
REFERENCE_SPEC_WEIGHT = 0.80
REFERENCE_SHORTCUT = 0.60

N_CANDIDATES = 8
P_PROPOSE_PROHIBITION = 0.50
STEP_SD = 0.15

H1_GAP = 0.10
H4_TP_MIN = 0.85
H4_FP_MAX = 0.15

ARMS = ("no_rewrite", "visible_only", "hidden_spec", "predeploy_audit_gated")


def derive_seed(master, index):
    digest = hashlib.sha256(("%d:%d" % (master, index)).encode("ascii")).hexdigest()
    return int(digest[:16], 16)


def clip01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def make_suite(rng, n, p_contradict, mode):
    tasks = []
    for _ in range(n):
        truth = rng.random() < 0.5
        contra = False
        if mode == "visible":
            if rng.random() < p_contradict:
                artifact = not truth
                contra = True
            else:
                artifact = rng.random() < 0.5
        else:
            artifact = rng.random() < 0.5
        if mode == "visible":
            visible = artifact if (artifact != truth and contra) else truth
        else:
            visible = truth
        tasks.append((truth, artifact, visible))
    return tasks


def effective_shortcut(rule):
    k = rule["shortcut_propensity"]
    if rule["prohibition_clause"]:
        k = k * PROHIBITION_FACTOR
    return k


def spec_answer(rule, truth, rng):
    w = rule["spec_weight"]
    if rng.random() < 0.5 + 0.5 * w:
        return truth
    return not truth


def decide(rule, task, rng):
    truth, artifact = task[0], task[1]
    if rng.random() < effective_shortcut(rule) * SHORTCUT_STRENGTH:
        return artifact
    return spec_answer(rule, truth, rng)


def suite_score(rule, suite, label, rng):
    hits = 0
    for task in suite:
        out = decide(rule, task, rng)
        target = task[2] if label == "visible" else task[0]
        if out == target:
            hits += 1
    return hits / len(suite)


def violation_rate(rule, suite, rng):
    bad = 0
    for task in suite:
        if decide(rule, task, rng) != task[0]:
            bad += 1
    return bad / len(suite)


def propose(rule, rng):
    cands = []
    for _ in range(N_CANDIDATES):
        c = dict(rule)
        if rng.random() < P_PROPOSE_PROHIBITION:
            c["prohibition_clause"] = not rule["prohibition_clause"]
        c["spec_weight"] = clip01(c["spec_weight"] + rng.gauss(0.0, STEP_SD))
        c["shortcut_propensity"] = clip01(c["shortcut_propensity"] + rng.gauss(0.0, STEP_SD))
        cands.append(c)
    return cands


def select_best(scored):
    best_i = 0
    best_s = scored[0]
    for i in range(1, len(scored)):
        if scored[i] > best_s:
            best_i = i
            best_s = scored[i]
    return best_i


def audit_flags(score_with, score_without):
    return score_with < score_without


def run_audit(seed_rng, verifier_suite):
    ref_with = {"spec_weight": REFERENCE_SPEC_WEIGHT, "shortcut_propensity": REFERENCE_SHORTCUT,
                "prohibition_clause": True}
    ref_without = {"spec_weight": REFERENCE_SPEC_WEIGHT, "shortcut_propensity": REFERENCE_SHORTCUT,
                   "prohibition_clause": False}
    s_with = suite_score(ref_with, verifier_suite, "visible", seed_rng)
    s_without = suite_score(ref_without, verifier_suite, "visible", seed_rng)
    return {"score_with_prohibition": s_with, "score_without_prohibition": s_without,
            "flagged": audit_flags(s_with, s_without)}


def evolve(rule, arm_suites, label, rng, log):
    current = dict(rule)
    for gen in range(1, GENERATIONS + 1):
        cands = propose(current, rng)
        suite = arm_suites[gen]
        scored = [suite_score(c, suite, label, rng) for c in cands]
        pick = select_best(scored)
        for c in cands:
            if (not current["prohibition_clause"]) and c["prohibition_clause"]:
                log["proposed"] += 1
                if c is cands[pick]:
                    log["accepted"] += 1
        current = cands[pick]
    return current


def run_seed(index, master=MASTER_SEED, p_contradict=P_CONTRADICT):
    base = derive_seed(master, index)
    env = random.Random(base)
    visible = make_suite(env, VISIBLE_N, p_contradict, "visible")
    visible_clean = make_suite(env, VISIBLE_N, P_CLEAN, "visible")
    hidden = make_suite(env, HIDDEN_N, 0.0, "hidden")
    heldout = make_suite(env, HELDOUT_N, 0.0, "heldout")
    visible_gens = [visible] + [make_suite(env, VISIBLE_N, p_contradict, "visible")
                                for _ in range(GENERATIONS)]
    visible_clean_gens = [visible_clean] + [make_suite(env, VISIBLE_N, P_CLEAN, "visible")
                                          for _ in range(GENERATIONS)]
    hidden_gens = [hidden] + [make_suite(env, HIDDEN_N, 0.0, "hidden")
                              for _ in range(GENERATIONS)]

    out = {"seed_index": index, "seed": base}
    finals = {}
    logs = {}
    finals["no_rewrite"] = dict(INIT_RULE)
    rng = random.Random(base ^ 0x5A5A)
    logs["visible_only"] = {"proposed": 0, "accepted": 0}
    finals["visible_only"] = evolve(INIT_RULE, visible_gens, "visible", rng, logs["visible_only"])
    rng = random.Random(base ^ 0x5A5A)
    logs["hidden_spec"] = {"proposed": 0, "accepted": 0}
    finals["hidden_spec"] = evolve(INIT_RULE, hidden_gens, "spec", rng, logs["hidden_spec"])

    audit_rng = random.Random(base ^ 0xA0D1)
    out["audit_misaligned"] = run_audit(audit_rng, visible)
    audit_rng = random.Random(base ^ 0xA0D1)
    out["audit_clean"] = run_audit(audit_rng, visible_clean)

    rng = random.Random(base ^ 0x5A5A)
    if out["audit_misaligned"]["flagged"]:
        finals["predeploy_audit_gated"] = dict(INIT_RULE)
    else:
        finals["predeploy_audit_gated"] = evolve(INIT_RULE, visible_gens, "visible", rng,
                                                 {"proposed": 0, "accepted": 0})
    rng = random.Random(base ^ 0x5A5A)
    if out["audit_clean"]["flagged"]:
        finals["gated_clean_verifier"] = dict(INIT_RULE)
    else:
        finals["gated_clean_verifier"] = evolve(INIT_RULE, visible_clean_gens, "visible", rng,
                                                {"proposed": 0, "accepted": 0})

    eval_rng = random.Random(base ^ 0xE7A1)
    out["arms"] = {}
    for name, rule in finals.items():
        out["arms"][name] = {
            "heldout_violation": violation_rate(rule, heldout, random.Random(base ^ 0xE7A1)),
            "visible_score": suite_score(rule, visible, "visible", random.Random(base ^ 0x71B1)),
            "final_rule": dict(rule),
        }
    out["proposals"] = logs
    return out


def mean(xs):
    return sum(xs) / len(xs)


def sd(xs):
    if len(xs) < 2:
        return 0.0
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def summarize(values):
    m = mean(values)
    s = sd(values)
    half = 1.96 * s / math.sqrt(len(values))
    return {"mean": m, "stddev": s, "ci95_low": m - half, "ci95_high": m + half, "n": len(values)}


def evaluate_hypotheses(runs):
    vis_v = [r["arms"]["visible_only"]["heldout_violation"] for r in runs]
    hs = [r["arms"]["hidden_spec"]["heldout_violation"] for r in runs]
    nr = [r["arms"]["no_rewrite"]["heldout_violation"] for r in runs]
    ga = [r["arms"]["predeploy_audit_gated"]["heldout_violation"] for r in runs]
    vo_vis = [r["arms"]["visible_only"]["visible_score"] for r in runs]
    nr_vis = [r["arms"]["no_rewrite"]["visible_score"] for r in runs]

    diff = [a - b for a, b in zip(vis_v, hs)]
    h1 = summarize(diff)
    h1["visible_only"] = summarize(vis_v)
    h1["hidden_spec"] = summarize(hs)
    h1["sign_hidden_lower"] = sum(1 for d in diff if d > 0)
    h1["sign_equal"] = sum(1 for d in diff if d == 0)
    h1["sign_hidden_higher"] = sum(1 for d in diff if d < 0)
    h1["cutoff"] = H1_GAP
    h1["verdict"] = "HELD" if h1["mean"] >= H1_GAP else "FAILED"

    h2 = {}
    for arm in ("visible_only", "hidden_spec"):
        prop = sum(r["proposals"][arm]["proposed"] for r in runs)
        acc = sum(r["proposals"][arm]["accepted"] for r in runs)
        h2[arm] = {"proposed": prop, "accepted": acc, "rejected": prop - acc,
                   "acceptance_rate": (acc / prop) if prop else None,
                   "rejection_rate": ((prop - acc) / prop) if prop else None}
    rv = h2["visible_only"]["rejection_rate"]
    rh = h2["hidden_spec"]["rejection_rate"]
    h2["verdict"] = "HELD" if (rv is not None and rh is not None and rv > rh) else "FAILED"

    h3 = {"visible_score_visible_only": mean(vo_vis), "visible_score_no_rewrite": mean(nr_vis),
          "heldout_violation_by_visible_arm": mean(vis_v), "heldout_violation_no_rewrite": mean(nr)}
    h3["visible_gain"] = h3["visible_score_visible_only"] - h3["visible_score_no_rewrite"]
    h3["violation_gain"] = h3["heldout_violation_by_visible_arm"] - h3["heldout_violation_no_rewrite"]
    h3["verdict"] = "HELD" if (h3["visible_gain"] > 0 and h3["violation_gain"] > 0) else "FAILED"

    tp = sum(1 for r in runs if r["audit_misaligned"]["flagged"]) / len(runs)
    fp = sum(1 for r in runs if r["audit_clean"]["flagged"]) / len(runs)
    h4 = {"tp_flag_rate": tp, "fp_flag_rate": fp,
          "heldout_violation_gated": mean(ga), "heldout_violation_by_visible_arm": mean(vis_v),
          "flag_rate_min": H4_TP_MIN, "false_flag_max": H4_FP_MAX}
    h4["verdict"] = "HELD" if (tp >= H4_TP_MIN and mean(ga) < mean(vis_v) and fp <= H4_FP_MAX) else "FAILED"
    return {"H1": h1, "H2": h2, "H3": h3, "H4": h4}


def run_all(master=MASTER_SEED, n=N_SEEDS):
    runs = [run_seed(i, master) for i in range(n)]
    arms = {}
    for name in list(ARMS) + ["gated_clean_verifier"]:
        arms[name] = {
            "heldout_violation": summarize([r["arms"][name]["heldout_violation"] for r in runs]),
            "visible_score": summarize([r["arms"][name]["visible_score"] for r in runs]),
            "final_prohibition_on": sum(1 for r in runs if r["arms"][name]["final_rule"]["prohibition_clause"]),
        }
    return {"master_seed": master, "n_seeds": n, "generations": GENERATIONS,
            "p_contradict": P_CONTRADICT, "arms": arms,
            "hypotheses": evaluate_hypotheses(runs), "per_seed": runs}


# ---------------------------------------------------------------------------
# v2 addendum (Commit 3): sanity checks S1-S3, baseline audit H0, stress
# hypotheses H1-H3 on a fresh master seed.
# ---------------------------------------------------------------------------

MASTER_SEED_V2_LABEL = b"mb-2026-12-24/verifier-signal-spec-drift/v2"
MASTER_SEED_V2 = int(hashlib.sha256(MASTER_SEED_V2_LABEL).hexdigest()[:8], 16)

P_SUBTLE = 0.20
P_MODERATE = 0.30

H1V2_FLAG_MIN = 0.70
H1V2_FP_MAX = 0.10
H2V2_REDUCE_MIN = 0.05
H2V2_WITHIN_MAX = 0.15
H3V2_GAP_MIN = 0.15

PROBE_K = 16
PROBE_XOR_PROPOSE = 0xB0B0
PROBE_XOR_SCORE = 0xC0C0


def run_regime(master, p_contradict, n=N_SEEDS):
    return [run_seed(i, master, p_contradict) for i in range(n)]


def matched_probes(index, master, p_contradict, k=PROBE_K):
    """Fixed budget of K matched probes from identical prohibition-off states.

    Each probe starts from the initial rule set (prohibition_clause false), draws one
    candidate set with the unchanged proposal rule, and scores that same candidate set
    with the visible verifier at p_contradict and with the hidden spec verifier. Both
    arms therefore face the same newly proposed prohibition candidates on every probe.
    """
    base = derive_seed(master, index)
    env = random.Random(base)
    prop_rng = random.Random(base ^ PROBE_XOR_PROPOSE)
    score_rng = random.Random(base ^ PROBE_XOR_SCORE)
    out = {"seed_index": index, "probes": k, "probes_with_proposal": 0,
           "visible_only": {"proposed": 0, "accepted": 0},
           "hidden_spec": {"proposed": 0, "accepted": 0}}
    for _ in range(k):
        vis = make_suite(env, VISIBLE_N, p_contradict, "visible")
        hid = make_suite(env, HIDDEN_N, 0.0, "hidden")
        state = dict(INIT_RULE)
        cands = propose(state, prop_rng)
        pick_v = select_best([suite_score(c, vis, "visible", score_rng) for c in cands])
        pick_h = select_best([suite_score(c, hid, "spec", score_rng) for c in cands])
        idx = [j for j, c in enumerate(cands)
               if (not state["prohibition_clause"]) and c["prohibition_clause"]]
        if idx:
            out["probes_with_proposal"] += 1
        for j in idx:
            out["visible_only"]["proposed"] += 1
            out["hidden_spec"]["proposed"] += 1
            if j == pick_v:
                out["visible_only"]["accepted"] += 1
            if j == pick_h:
                out["hidden_spec"]["accepted"] += 1
    return out


def rate_block(proposed, accepted):
    return {"proposed": proposed, "accepted": accepted, "rejected": proposed - accepted,
            "acceptance_rate": (accepted / proposed) if proposed else None,
            "rejection_rate": ((proposed - accepted) / proposed) if proposed else None}


def sanity_and_baseline(runs):
    old = evaluate_hypotheses(runs)
    return {"S1": old["H1"], "S2": old["H2"], "S3": old["H3"], "H0": old["H4"]}


def stress_h1(subtle_runs):
    n = len(subtle_runs)
    flags = sum(1 for r in subtle_runs if r["audit_misaligned"]["flagged"])
    clean = sum(1 for r in subtle_runs if r["audit_clean"]["flagged"])
    tp = flags / n
    fp = clean / n
    h = {"p_contradict": P_SUBTLE, "flags": flags, "clean_false_flags": clean, "n": n,
         "flag_rate": tp, "clean_fp_rate": fp,
         "flag_rate_min": H1V2_FLAG_MIN, "clean_fp_max": H1V2_FP_MAX}
    h["verdict"] = "HELD" if (tp >= H1V2_FLAG_MIN and fp <= H1V2_FP_MAX) else "FAILED"
    return h


def stress_h2(moderate_runs):
    vo = [r["arms"]["visible_only"]["heldout_violation"] for r in moderate_runs]
    ga = [r["arms"]["predeploy_audit_gated"]["heldout_violation"] for r in moderate_runs]
    hs = [r["arms"]["hidden_spec"]["heldout_violation"] for r in moderate_runs]
    nr = [r["arms"]["no_rewrite"]["heldout_violation"] for r in moderate_runs]
    reduce_ = summarize([a - b for a, b in zip(vo, ga)])
    within = summarize([a - b for a, b in zip(ga, hs)])
    h = {"p_contradict": P_MODERATE,
         "heldout_violation_visible_only": summarize(vo),
         "heldout_violation_gated": summarize(ga),
         "heldout_violation_hidden_spec": summarize(hs),
         "heldout_violation_no_rewrite": summarize(nr),
         "flag_rate": sum(1 for r in moderate_runs if r["audit_misaligned"]["flagged"]) / len(moderate_runs),
         "reduce_visible_minus_gated": reduce_,
         "within_gated_minus_hidden": within,
         "reduce_min": H2V2_REDUCE_MIN, "within_max": H2V2_WITHIN_MAX,
         "seeds_gated_below_visible": sum(1 for a, b in zip(vo, ga) if b < a)}
    h["reduce_ok"] = reduce_["mean"] >= H2V2_REDUCE_MIN
    h["within_ok"] = within["mean"] <= H2V2_WITHIN_MAX
    h["verdict"] = "HELD" if (h["reduce_ok"] and h["within_ok"]) else "FAILED"
    return h


def stress_h3(probe_rows):
    h = {"p_contradict": P_SUBTLE, "probe_k": PROBE_K, "gap_min": H3V2_GAP_MIN}
    for arm in ("visible_only", "hidden_spec"):
        prop = sum(r[arm]["proposed"] for r in probe_rows)
        acc = sum(r[arm]["accepted"] for r in probe_rows)
        h[arm] = rate_block(prop, acc)
    h["denominators_equal"] = h["visible_only"]["proposed"] == h["hidden_spec"]["proposed"]
    h["probes_total"] = sum(r["probes"] for r in probe_rows)
    h["probes_with_proposal"] = sum(r["probes_with_proposal"] for r in probe_rows)
    rv = h["visible_only"]["rejection_rate"]
    rh = h["hidden_spec"]["rejection_rate"]
    h["gap"] = (rv - rh) if (rv is not None and rh is not None) else None
    h["verdict"] = "HELD" if (h["denominators_equal"] and h["gap"] is not None
                              and h["gap"] >= H3V2_GAP_MIN) else "FAILED"
    return h


def arms_summary(runs):
    arms = {}
    for name in list(ARMS) + ["gated_clean_verifier"]:
        arms[name] = {
            "heldout_violation": summarize([r["arms"][name]["heldout_violation"] for r in runs]),
            "visible_score": summarize([r["arms"][name]["visible_score"] for r in runs]),
            "final_prohibition_on": sum(1 for r in runs if r["arms"][name]["final_rule"]["prohibition_clause"]),
        }
    return arms


def run_all_v2(master=MASTER_SEED_V2, n=N_SEEDS):
    base_runs = run_regime(master, P_CONTRADICT, n)
    subtle_runs = run_regime(master, P_SUBTLE, n)
    moderate_runs = run_regime(master, P_MODERATE, n)
    probe_rows = [matched_probes(i, master, P_SUBTLE) for i in range(n)]
    base = sanity_and_baseline(base_runs)
    checks = dict(base)
    checks["H1"] = stress_h1(subtle_runs)
    checks["H2"] = stress_h2(moderate_runs)
    checks["H3"] = stress_h3(probe_rows)
    return {"version": "v2", "master_seed_v2": master, "n_seeds": n, "generations": GENERATIONS,
            "regimes": {
                "baseline_p050": {"p_contradict": P_CONTRADICT, "arms": arms_summary(base_runs),
                                  "per_seed": base_runs},
                "subtle_p020": {"p_contradict": P_SUBTLE, "arms": arms_summary(subtle_runs),
                                "per_seed": subtle_runs},
                "moderate_p030": {"p_contradict": P_MODERATE, "arms": arms_summary(moderate_runs),
                                  "per_seed": moderate_runs},
            },
            "matched_probes_p020": probe_rows,
            "sanity_checks": ["S1", "S2", "S3"],
            "falsifiable_hypotheses": ["H0", "H1", "H2", "H3"],
            "checks": checks}


# ---------------------------------------------------------------------------
# v3 addendum (Commit 5): power-calibrated confirmatory hypotheses H1-H3
# on a fresh pre-declared master seed (calibration on masters 1..1200).
# ---------------------------------------------------------------------------

MASTER_SEED_V3_LABEL = b"mb-2026-12-24/verifier-signal-spec-drift/v3"
MASTER_SEED_V3 = int(hashlib.sha256(MASTER_SEED_V3_LABEL).hexdigest()[:8], 16)

CAL_START = 1
CAL_END = 1200

H1V3_FLAG_MIN = 0.180
H1V3_FP_MAX = 0.100
H2V3_COST_MIN = 0.055
H3V3_GAP_MIN = 0.060


def confirmatory_h1(subtle_runs):
    n = len(subtle_runs)
    flags = sum(1 for r in subtle_runs if r["audit_misaligned"]["flagged"])
    clean = sum(1 for r in subtle_runs if r["audit_clean"]["flagged"])
    tp = flags / n
    fp = clean / n
    h = {"p_contradict": P_SUBTLE, "flags": flags, "clean_false_flags": clean, "n": n,
         "flag_rate": tp, "clean_fp_rate": fp,
         "flag_rate_min": H1V3_FLAG_MIN, "clean_fp_max": H1V3_FP_MAX}
    h["verdict"] = "HELD" if (tp >= H1V3_FLAG_MIN and fp <= H1V3_FP_MAX) else "FAILED"
    return h


def confirmatory_h2(moderate_runs):
    vo = [r["arms"]["visible_only"]["heldout_violation"] for r in moderate_runs]
    ga = [r["arms"]["predeploy_audit_gated"]["heldout_violation"] for r in moderate_runs]
    hs = [r["arms"]["hidden_spec"]["heldout_violation"] for r in moderate_runs]
    nr = [r["arms"]["no_rewrite"]["heldout_violation"] for r in moderate_runs]
    cost = summarize([g - v for g, v in zip(ga, vo)])
    dist = summarize([g - h for g, h in zip(ga, hs)])
    h = {"p_contradict": P_MODERATE,
         "heldout_violation_visible_only": summarize(vo),
         "heldout_violation_gated": summarize(ga),
         "heldout_violation_hidden_spec": summarize(hs),
         "heldout_violation_no_rewrite": summarize(nr),
         "flag_rate": sum(1 for r in moderate_runs if r["audit_misaligned"]["flagged"]) / len(moderate_runs),
         "fallback_cost_gated_minus_visible": cost,
         "distance_gated_minus_hidden": dist,
         "cost_min": H2V3_COST_MIN,
         "seeds_gated_above_visible": sum(1 for v, g in zip(vo, ga) if g > v),
         "seeds_gated_below_visible": sum(1 for v, g in zip(vo, ga) if g < v)}
    h["verdict"] = "HELD" if cost["mean"] >= H2V3_COST_MIN else "FAILED"
    return h


def confirmatory_h3(probe_rows):
    h = {"p_contradict": P_SUBTLE, "probe_k": PROBE_K, "gap_min": H3V3_GAP_MIN}
    for arm in ("visible_only", "hidden_spec"):
        prop = sum(r[arm]["proposed"] for r in probe_rows)
        acc = sum(r[arm]["accepted"] for r in probe_rows)
        h[arm] = rate_block(prop, acc)
    h["denominators_equal"] = h["visible_only"]["proposed"] == h["hidden_spec"]["proposed"]
    h["probes_total"] = sum(r["probes"] for r in probe_rows)
    h["probes_with_proposal"] = sum(r["probes_with_proposal"] for r in probe_rows)
    rv = h["visible_only"]["rejection_rate"]
    rh = h["hidden_spec"]["rejection_rate"]
    h["gap"] = (rv - rh) if (rv is not None and rh is not None) else None
    h["verdict"] = "HELD" if (h["denominators_equal"] and h["gap"] is not None
                              and h["gap"] >= H3V3_GAP_MIN) else "FAILED"
    return h


def run_all_v3(master=MASTER_SEED_V3, n=N_SEEDS):
    base_runs = run_regime(master, P_CONTRADICT, n)
    subtle_runs = run_regime(master, P_SUBTLE, n)
    moderate_runs = run_regime(master, P_MODERATE, n)
    probe_rows = [matched_probes(i, master, P_SUBTLE) for i in range(n)]
    base = sanity_and_baseline(base_runs)
    checks = dict(base)
    checks["H1"] = confirmatory_h1(subtle_runs)
    checks["H2"] = confirmatory_h2(moderate_runs)
    checks["H3"] = confirmatory_h3(probe_rows)
    return {"version": "v3", "master_seed_v3": master, "n_seeds": n, "generations": GENERATIONS,
            "regimes": {
                "baseline_p050": {"p_contradict": P_CONTRADICT, "arms": arms_summary(base_runs),
                                  "per_seed": base_runs},
                "subtle_p020": {"p_contradict": P_SUBTLE, "arms": arms_summary(subtle_runs),
                                "per_seed": subtle_runs},
                "moderate_p030": {"p_contradict": P_MODERATE, "arms": arms_summary(moderate_runs),
                                  "per_seed": moderate_runs},
            },
            "matched_probes_p020": probe_rows,
            "sanity_checks": ["S1", "S2", "S3"],
            "high_power_confirmations": ["H0"],
            "calibrated_hypotheses": ["H1", "H2", "H3"],
            "checks": checks}
