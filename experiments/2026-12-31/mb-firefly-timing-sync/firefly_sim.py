"""Clean-room stdlib toy: telling coupling from a shared slot preference by one trace statistic.

Idea only from arXiv 2612.46851. Hand-written rules; does not reproduce the paper's results.
"""
import hashlib
import inspect
import json
import os
import random
import sys
from fractions import Fraction

N_AGENTS = 12
N_SLOTS = 8
N_ROUNDS = 30
ARMS = ("coupling", "shared")
DRAW_MOD = 2000
COUPLING_CUT = 700  # 700/2000 = 7/20
SHARED_CUT = 780  # 780/2000 = 39/100
PERSONAL_CUT = 11  # 11/20
S_CUT = Fraction(3, 4)
H1_BAR = Fraction(3, 4)
SEED_OFFSET = 10 ** 9 + 1
SEED_SPAN = 2 ** 62
LABEL_PREFIX = "mb-firefly-timing-sync/2026-12-31/"
N_LOCKED = 80
N_BATCHES = 40
BATCH_SIZE = 80
N_TEST = 80
FOLDER_NAME = "mb-firefly-timing-sync"
FOOTER = "Do not merge experiment PRs without Ork review."
DAY_HEADER = (
    "# experiments/2026-12-31\n\n"
    "| experiment folder | paper | one-line result |\n"
    "|---|---|---|\n"
)
ROW_PREFIX = "| [mb-firefly-timing-sync](mb-firefly-timing-sync/) | [arXiv 2612.46851](https://arxiv.org/abs/2612.46851) | "
MARKERS = ("<" * 7, ">" * 7)

# Frozen reference classifiers, fitted on the pooled calibration traces (see PREREG.md).
CONC_THRESHOLD = Fraction(19, 40)
CONC_DIRECTION = "<"
PERS_THRESHOLD = Fraction(18, 19)
PERS_DIRECTION = "<"

CAVEAT = (
    "caveat: this holds only for these two hand-written rules at matched concentration "
    "and does not show how to tell copying from shared preference in real agents."
)


def derive_seed(label):
    digest = hashlib.sha256(label.encode("ascii")).digest()
    return int.from_bytes(digest[:8], "big") % SEED_SPAN + SEED_OFFSET


def locked_seeds():
    return [derive_seed(LABEL_PREFIX + "locked/%d" % i) for i in range(N_LOCKED)]


def batch_seeds(kind, b):
    return [derive_seed(LABEL_PREFIX + "%s/%d/%d" % (kind, b, i)) for i in range(BATCH_SIZE)]


def test_seeds(n=N_TEST):
    return [derive_seed(LABEL_PREFIX + "test/%d" % i) for i in range(n)]


def all_seed_groups():
    groups = {"locked": locked_seeds(), "test": test_seeds()}
    for kind in ("calibration", "audit"):
        for b in range(N_BATCHES):
            groups["%s/%d" % (kind, b)] = batch_seeds(kind, b)
    return groups


def modal_slot(choices):
    counts = [0] * N_SLOTS
    for c in choices:
        counts[c] += 1
    best = max(counts)
    for s in range(N_SLOTS):
        if counts[s] == best:
            return s
    raise ValueError("no choices")


def simulate_pair(seed):
    """Return {arm: trace}; a trace is a tuple of 30 tuples of 12 choices."""
    key = (seed, COUPLING_CUT, SHARED_CUT)
    cached = _PAIR_CACHE.get(key)
    if cached is not None:
        return cached
    pair = _simulate_pair(seed)
    _PAIR_CACHE[key] = pair
    return pair


_PAIR_CACHE = {}


def _simulate_pair(seed):
    rng = random.Random(seed)
    personal = [rng.randrange(N_SLOTS) for _ in range(N_AGENTS)]
    draws = []
    for _ in range(N_ROUNDS):
        draws.append([
            (rng.randrange(DRAW_MOD), rng.randrange(20), rng.randrange(N_SLOTS))
            for _ in range(N_AGENTS)
        ])
    out = {}
    for arm in ARMS:
        prev_modal = modal_slot(personal)
        trace = []
        for r in range(N_ROUNDS):
            row = []
            for a in range(N_AGENTS):
                arm_draw, indep_draw, fallback = draws[r][a]
                if arm == "coupling" and arm_draw < COUPLING_CUT:
                    choice = prev_modal
                elif arm == "shared" and arm_draw < SHARED_CUT:
                    choice = 0
                elif indep_draw < PERSONAL_CUT:
                    choice = personal[a]
                else:
                    choice = fallback
                row.append(choice)
            row = tuple(row)
            trace.append(row)
            prev_modal = modal_slot(row)
        out[arm] = tuple(trace)
    return out


def most_used_slot(trace, first, last):
    """Most-used slot over all choices in rounds first..last (1-based, inclusive)."""
    flat = []
    for r in range(first - 1, last):
        flat.extend(trace[r])
    return modal_slot(flat)


def statistic_a(trace):
    return most_used_slot(trace, 11, 20)


def statistic_s(trace):
    a = statistic_a(trace)
    hits = 0
    for r in range(21, 31):
        if modal_slot(trace[r - 1]) == a:
            hits += 1
    return Fraction(hits, 10)


def label_from_s(s):
    s = Fraction(s)
    if s < S_CUT:
        return "coupling"
    return "shared"


def classify(trace):
    return label_from_s(statistic_s(trace))


def concentration(trace):
    total = 0
    for r in range(21, 31):
        counts = [0] * N_SLOTS
        for c in trace[r - 1]:
            counts[c] += 1
        total += max(counts)
    return Fraction(total, 10 * N_AGENTS)


def persistence(trace):
    modals = [modal_slot(trace[r - 1]) for r in range(11, 31)]
    same = 0
    for i in range(len(modals) - 1):
        if modals[i] == modals[i + 1]:
            same += 1
    return Fraction(same, 19)


def apply_reference(x, threshold, direction):
    if direction == ">=":
        if x >= threshold:
            return "shared"
        return "coupling"
    if direction == "<":
        if x < threshold:
            return "shared"
        return "coupling"
    raise ValueError("unknown direction")


def classify_concentration(trace):
    return apply_reference(concentration(trace), CONC_THRESHOLD, CONC_DIRECTION)


def classify_persistence(trace):
    return apply_reference(persistence(trace), PERS_THRESHOLD, PERS_DIRECTION)


def fit_reference(samples):
    """samples: list of (feature, arm). Returns (threshold, direction, correct).

    Candidates are the distinct observed feature values. Ties go to the lowest
    threshold, then to the >= direction.
    """
    values = sorted(set(x for x, _ in samples))
    n_ge_shared = {}
    n_coupling_ge = {}
    total_shared = sum(1 for _, arm in samples if arm == "shared")
    total_coupling = len(samples) - total_shared
    # sweep: for threshold t, x >= t means values >= t
    best = None
    # count per value
    per_value = {}
    for x, arm in samples:
        c = per_value.setdefault(x, [0, 0])
        if arm == "shared":
            c[0] += 1
        else:
            c[1] += 1
    ge_shared = total_shared
    coupling_ge = total_coupling
    for t in values:
        # x >= t
        ge_shared_pred_correct = ge_shared + (coupling_ge and 0) + (total_coupling - coupling_ge)
        # shared if x >= t: correct = shared with x>=t + coupling with x<t
        correct_ge = ge_shared + (total_coupling - coupling_ge)
        # shared if x < t: correct = shared with x<t + coupling with x>=t
        correct_lt = (total_shared - ge_shared) + coupling_ge
        for direction, correct in ((">=", correct_ge), ("<", correct_lt)):
            key = (-correct, t, 0 if direction == ">=" else 1)
            if best is None or key < best[0]:
                best = (key, t, direction, correct)
        ge_shared -= per_value[t][0]
        coupling_ge -= per_value[t][1]
    return best[1], best[2], best[3]


def trace_rows(seeds):
    rows = []
    for seed in seeds:
        pair = simulate_pair(seed)
        for arm in ARMS:
            trace = pair[arm]
            rows.append({
                "seed": seed,
                "arm": arm,
                "trace": trace,
                "s": statistic_s(trace),
                "label": classify(trace),
                "conc": concentration(trace),
                "pers": persistence(trace),
            })
    return rows


def summarize(rows):
    n = len(rows)
    correct = sum(1 for r in rows if r["label"] == r["arm"])
    per_arm = {}
    mean_conc = {}
    for arm in ARMS:
        sub = [r for r in rows if r["arm"] == arm]
        per_arm[arm] = {
            "correct": sum(1 for r in sub if r["label"] == arm),
            "n": len(sub),
            "accuracy": Fraction(sum(1 for r in sub if r["label"] == arm), len(sub)),
        }
        mean_conc[arm] = sum((r["conc"] for r in sub), Fraction(0)) / len(sub)
    conc_correct = sum(
        1 for r in rows
        if apply_reference(r["conc"], CONC_THRESHOLD, CONC_DIRECTION) == r["arm"]
    )
    pers_correct = sum(
        1 for r in rows
        if apply_reference(r["pers"], PERS_THRESHOLD, PERS_DIRECTION) == r["arm"]
    )
    by_seed = {}
    for r in rows:
        by_seed.setdefault(r["seed"], {})[r["arm"]] = r["conc"]
    diffs = [v["coupling"] - v["shared"] for v in by_seed.values()]
    paired = sum(diffs, Fraction(0)) / len(diffs)
    accuracy = Fraction(correct, n)
    outcome = "HELD" if accuracy >= H1_BAR else "FAILED"
    return {
        "n_traces": n,
        "correct": correct,
        "accuracy": accuracy,
        "per_arm": per_arm,
        "conc_ref_correct": conc_correct,
        "conc_ref_accuracy": Fraction(conc_correct, n),
        "pers_ref_correct": pers_correct,
        "pers_ref_accuracy": Fraction(pers_correct, n),
        "mean_conc": mean_conc,
        "paired_difference": paired,
        "outcome": outcome,
    }


def fs(x):
    x = Fraction(x)
    return "%d/%d" % (x.numerator, x.denominator)


def outcome_sentence(title, summ, in_sample=False):
    note = " (in-sample)" if in_sample else ""
    return (
        "%s %s: accuracy %s (%d of %d traces); concentration-reference accuracy%s %s; "
        "persistence-reference accuracy%s %s; %s"
        % (
            title,
            summ["outcome"],
            fs(summ["accuracy"]),
            summ["correct"],
            summ["n_traces"],
            note,
            fs(summ["conc_ref_accuracy"]),
            note,
            fs(summ["pers_ref_accuracy"]),
            CAVEAT,
        )
    )


def summary_json(summ, in_sample=False):
    return {
        "h1_outcome": summ["outcome"],
        "h1_correct": summ["correct"],
        "n_traces": summ["n_traces"],
        "h1_accuracy": fs(summ["accuracy"]),
        "h1_bar": fs(H1_BAR),
        "per_arm": {
            arm: {
                "correct": summ["per_arm"][arm]["correct"],
                "n": summ["per_arm"][arm]["n"],
                "accuracy": fs(summ["per_arm"][arm]["accuracy"]),
            }
            for arm in ARMS
        },
        "concentration_reference_accuracy": fs(summ["conc_ref_accuracy"]),
        "concentration_reference_correct": summ["conc_ref_correct"],
        "persistence_reference_accuracy": fs(summ["pers_ref_accuracy"]),
        "persistence_reference_correct": summ["pers_ref_correct"],
        "reference_accuracies_in_sample": in_sample,
        "mean_concentration": {arm: fs(summ["mean_conc"][arm]) for arm in ARMS},
        "paired_difference_coupling_minus_preference": fs(summ["paired_difference"]),
        "caveat": CAVEAT,
    }


def batch_summaries(kind):
    out = []
    pooled = []
    for b in range(N_BATCHES):
        rows = trace_rows(batch_seeds(kind, b))
        pooled.extend(rows)
        out.append(summarize(rows))
    return out, pooled


def prior_block(kind, batches, pooled_summ):
    met = sum(1 for s in batches if s["outcome"] == "HELD")
    mean_acc = sum((s["accuracy"] for s in batches), Fraction(0)) / len(batches)
    in_sample = kind == "calibration"
    lines = []
    for b, s in enumerate(batches):
        lines.append(outcome_sentence("%s batch %d H1" % (kind, b), s, in_sample))
    return {
        "kind": kind,
        "n_batches": len(batches),
        "batch_size_seeds": BATCH_SIZE,
        "prior_held_batches": met,
        "prior_held_rate": fs(Fraction(met, len(batches))),
        "mean_batch_accuracy": fs(mean_acc),
        "pooled": summary_json(pooled_summ, in_sample),
        "prior_rate_line": (
            "Prior HELD rate on %s batches: %d of %d (%s); mean batch accuracy %s; "
            "pooled accuracy %s (%d of %d traces); concentration-reference accuracy%s %s; "
            "persistence-reference accuracy%s %s; %s"
            % (
                kind,
                met,
                len(batches),
                fs(Fraction(met, len(batches))),
                fs(mean_acc),
                fs(pooled_summ["accuracy"]),
                pooled_summ["correct"],
                pooled_summ["n_traces"],
                " (in-sample)" if in_sample else "",
                fs(pooled_summ["conc_ref_accuracy"]),
                " (in-sample)" if in_sample else "",
                fs(pooled_summ["pers_ref_accuracy"]),
                CAVEAT,
            )
        ),
        "batches": [
            dict(summary_json(s, in_sample), batch=b, line=lines[b])
            for b, s in enumerate(batches)
        ],
    }


def hand_trace(a_slot, hits, other_slot):
    """Rounds 11-20 all use a_slot; among rounds 21-30, the first hits use modal slot a_slot."""
    trace = []
    for r in range(1, 31):
        if 11 <= r <= 20:
            slot = a_slot
        elif 21 <= r <= 30:
            slot = a_slot if r - 20 <= hits else other_slot
        else:
            slot = other_slot
        trace.append(tuple([slot] * N_AGENTS))
    return tuple(trace)


def classifier_reads_choices_only(fn=None):
    """Walk the classifier and every module function it references."""
    fn = classify if fn is None else fn
    sig = inspect.signature(fn)
    if list(sig.parameters) != ["trace"]:
        return False
    forbidden = {
        "simulate_pair", "_simulate_pair", "_PAIR_CACHE", "derive_seed", "locked_seeds",
        "test_seeds", "batch_seeds", "all_seed_groups", "ARMS", "random", "hashlib",
    }
    seen = set()
    stack = [fn.__code__]
    while stack:
        code = stack.pop()
        if id(code) in seen:
            continue
        seen.add(id(code))
        for const in code.co_consts:
            if inspect.iscode(const):
                stack.append(const)
        for name in code.co_names:
            if name in forbidden:
                return False
            obj = fn.__globals__.get(name)
            if inspect.isfunction(obj) and obj.__module__ == fn.__module__:
                stack.append(obj.__code__)
    return True


def sanity_checks(seeds, rows):
    non_empty = len(seeds) > 0 and len(rows) == len(seeds) * len(ARMS)
    replay = non_empty
    recorded = {(r["seed"], r["arm"]): r["trace"] for r in rows}
    for seed in seeds:
        first = _simulate_pair(seed)
        second = _simulate_pair(seed)
        if first != second:
            replay = False
        for arm in ARMS:
            if recorded.get((seed, arm)) != first[arm]:
                replay = False
    duplicate = non_empty
    for r in rows:
        independent = [list(row) for row in r["trace"]]
        label = classify(r["trace"])
        if (
            classify(independent) != label
            or label != r["label"]
            or classify_concentration(independent) != classify_concentration(r["trace"])
            or classify_persistence(independent) != classify_persistence(r["trace"])
        ):
            duplicate = False
    shape = non_empty and all(
        len(r["trace"]) == N_ROUNDS
        and all(len(row) == N_AGENTS for row in r["trace"])
        and all(isinstance(c, int) and not isinstance(c, bool) and 0 <= c < N_SLOTS for row in r["trace"] for c in row)
        for r in rows
    )

    def hand_ok(hits, label):
        trace = hand_trace(4, hits, 6)
        return (
            statistic_a(trace) == 4
            and statistic_s(trace) == Fraction(hits, 10)
            and classify(trace) == label
        )

    return {
        "deterministic_replay": replay,
        "duplicate_trace_same_label": duplicate,
        "classifier_reads_choices_only": classifier_reads_choices_only(),
        "choices_in_range_with_shape": shape,
        "hand_made_seven_of_ten": hand_ok(7, "coupling"),
        "hand_made_eight_of_ten": hand_ok(8, "shared"),
        "rule_at_three_quarters": label_from_s(Fraction(3, 4)) == "shared",
        "rule_just_below_three_quarters": label_from_s(Fraction(3, 4) - Fraction(1, 1000)) == "coupling",
    }


def dumps(obj):
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def day_row(summ):
    return ROW_PREFIX + outcome_sentence("H1", summ) + " |\n"


def build_day_readme(existing, row):
    """Return day README text with this experiment's row present exactly once."""
    if existing is None:
        return DAY_HEADER + row + "\n" + FOOTER + "\n"
    lines = existing.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    if any(ln.startswith(ROW_PREFIX) for ln in lines):
        # replace this experiment's row in place and drop any duplicate
        out = []
        placed = False
        for ln in lines:
            if ln.startswith(ROW_PREFIX):
                if not placed:
                    out.append(row.rstrip("\n"))
                    placed = True
            else:
                out.append(ln)
        lines = out
        while lines and lines[-1].strip() == "":
            lines.pop()
        if lines and lines[-1].strip() == FOOTER and sum(1 for ln in lines if ln.strip() == FOOTER) == 1:
            return "\n".join(lines) + "\n"
        lines = [ln for ln in lines if not ln.startswith(ROW_PREFIX)]
    # drop footer lines and trailing blank lines, then re-add the footer once
    while lines and (lines[-1].strip() == "" or lines[-1].strip() == FOOTER):
        lines.pop()
    # insert row after the last table line
    idx = -1
    for i, ln in enumerate(lines):
        if ln.startswith("|"):
            idx = i
    if idx < 0:
        lines.append(row.rstrip("\n"))
    else:
        lines.insert(idx + 1, row.rstrip("\n"))
    return "\n".join(lines) + "\n\n" + FOOTER + "\n"


def results_md(summ, cal, aud, sanity):
    parts = []
    parts.append("# RESULTS: mb-firefly-timing-sync\n\n")
    parts.append(outcome_sentence("H1", summ) + "\n\n")
    parts.append("## Accuracy\n\n")
    parts.append("| arm | correct | traces | accuracy |\n|---|---|---|---|\n")
    for arm in ARMS:
        pa = summ["per_arm"][arm]
        parts.append("| %s | %d | %d | %s |\n" % (arm, pa["correct"], pa["n"], fs(pa["accuracy"])))
    parts.append("| both | %d | %d | %s |\n\n" % (summ["correct"], summ["n_traces"], fs(summ["accuracy"])))
    parts.append("## References (not hypotheses)\n\n")
    parts.append("- Chance: 1/2.\n")
    parts.append(
        "- Concentration-only reference (shared if concentration < %s): accuracy %s (%d of %d).\n"
        % (fs(CONC_THRESHOLD), fs(summ["conc_ref_accuracy"]), summ["conc_ref_correct"], summ["n_traces"])
    )
    parts.append(
        "- Adjacent-round modal persistence reference (shared if persistence < %s): accuracy %s (%d of %d).\n\n"
        % (fs(PERS_THRESHOLD), fs(summ["pers_ref_accuracy"]), summ["pers_ref_correct"], summ["n_traces"])
    )
    parts.append("## Concentration matching check\n\n")
    parts.append("- Mean concentration, coupling: %s\n" % fs(summ["mean_conc"]["coupling"]))
    parts.append("- Mean concentration, shared preference: %s\n" % fs(summ["mean_conc"]["shared"]))
    parts.append(
        "- Paired difference (coupling minus shared preference), mean over seeds: %s\n\n"
        % fs(summ["paired_difference"])
    )
    parts.append("## Prior rates recorded before the locked run\n\n")
    parts.append("- " + cal["prior_rate_line"] + "\n")
    parts.append("- " + aud["prior_rate_line"] + "\n\n")
    parts.append("## Sanity checks\n\n")
    labels = [
        ("deterministic_replay", "Deterministic replay from the same seed"),
        ("duplicate_trace_same_label", "Duplicating each trace gives identical labels"),
        ("classifier_reads_choices_only", "The classifier takes only observed choices, never the arm label or seed"),
        ("choices_in_range_with_shape", "Every choice is in 0-7 and every trace has 30 rounds of 12 choices"),
        ("hand_made_seven_of_ten", "Hand-made trace with S = 7/10 is labelled coupling"),
        ("hand_made_eight_of_ten", "Hand-made trace with S = 8/10 receives the label shared"),
        ("rule_at_three_quarters", "Decision rule at S exactly 3/4 labels shared"),
        ("rule_just_below_three_quarters", "Decision rule at S = 3/4 - 1/1000 labels coupling"),
    ]
    for key, text in labels:
        parts.append("- %s: %s\n" % (text, "yes" if sanity[key] else "no"))
    parts.append("\nH1 is HELD only when accuracy is at least 3/4 (120 of 160).\n")
    return "".join(parts)


def readme_md(summ, cal, aud):
    parts = []
    parts.append("# mb-firefly-timing-sync\n\n")
    parts.append(
        "Clean-room stdlib toy inspired by the idea in arXiv 2612.46851, "
        "\"The Firefly Effect: Emergent Temporal Synchronization of Multi-Agent LLMs\" "
        "(https://arxiv.org/abs/2612.46851). The toy uses hand-written rules and does not "
        "reproduce the paper's results. The paper's code repository has no licence and was not read or copied. "
        "Zero model calls.\n\n"
    )
    parts.append("## Question\n\n")
    parts.append(
        "When copying and a shared preference produce about the same concentration of choices, "
        "can an observer who sees only the choices tell the two apart with one statistic?\n\n"
    )
    parts.append("## Result\n\n")
    parts.append(outcome_sentence("H1", summ) + "\n\n")
    parts.append(
        "Per arm: coupling %s (%d of %d traces), shared preference %s (%d of %d).\n\n"
        % (
            fs(summ["per_arm"]["coupling"]["accuracy"]),
            summ["per_arm"]["coupling"]["correct"],
            summ["per_arm"]["coupling"]["n"],
            fs(summ["per_arm"]["shared"]["accuracy"]),
            summ["per_arm"]["shared"]["correct"],
            summ["per_arm"]["shared"]["n"],
        )
    )
    parts.append(
        "Mean concentration: coupling %s, shared preference %s; paired difference (coupling minus shared preference) %s. "
        "Concentration is a matching check only.\n\n"
        % (fs(summ["mean_conc"]["coupling"]), fs(summ["mean_conc"]["shared"]), fs(summ["paired_difference"]))
    )
    parts.append("## Prior rates\n\n")
    parts.append("- " + cal["prior_rate_line"] + "\n")
    parts.append("- " + aud["prior_rate_line"] + "\n\n")
    parts.append("## Disclosures\n\n")
    parts.append("- Earlier hypotheses were replaced after exploration.\n")
    parts.append("- The statistic was chosen from six tried.\n")
    parts.append("- The shared-preference probability 0.39 and the 3/4 cutoff were fitted on calibration seeds.\n")
    parts.append("- R's development accuracy was 0.7313 (SE 0.0294).\n")
    parts.append("- This is a replication on fresh seeds rather than an independent test.\n")
    parts.append(
        "- Modal ties go to the lowest slot and the shared slot is 0, which slightly favours the shared slot.\n"
    )
    parts.append("- Reference classifiers are not hypotheses. Calibration reference accuracies are in-sample.\n\n")
    parts.append("## Files\n\n")
    parts.append(
        "- PREREG.md: preregistration.\n"
        "- firefly_sim.py: simulator, statistic, references, and generators for every result file.\n"
        "- run_experiment.py: writes the result files into a new output folder.\n"
        "- commit_order_check.py: checks the commit-1 and commit-2 states.\n"
        "- results.json, RESULTS.md, calibration.json, audit.json: results.\n"
        "- SHA256SUMS: digests of the other files in this folder.\n\n"
    )
    parts.append("## Run\n\n")
    parts.append("    python3 -I -B run_experiment.py --out NEW_EMPTY_FOLDER\n")
    parts.append("    python3 -B -m unittest\n\n")
    parts.append("Implementation complete, not self-verified.\n")
    return "".join(parts)


def generate_outputs(seeds, existing_day_readme=None):
    """Build every commit-2 file as text. seeds is the evaluation seed list."""
    rows = trace_rows(seeds)
    summ = summarize(rows)
    sanity = sanity_checks(seeds, rows)
    cal_batches, cal_pooled = batch_summaries("calibration")
    aud_batches, aud_pooled = batch_summaries("audit")
    cal = prior_block("calibration", cal_batches, summarize(cal_pooled))
    aud = prior_block("audit", aud_batches, summarize(aud_pooled))
    conc_samples = [(r["conc"], r["arm"]) for r in cal_pooled]
    pers_samples = [(r["pers"], r["arm"]) for r in cal_pooled]
    ct, cd, cc = fit_reference(conc_samples)
    pt, pd_, pc = fit_reference(pers_samples)
    results = {
        "experiment": FOLDER_NAME,
        "h1": summary_json(summ),
        "seed_count": len(seeds),
        "sanity": sanity,
        "references": {
            "chance": "1/2",
            "concentration": {"threshold": fs(CONC_THRESHOLD), "direction_preference_if": CONC_DIRECTION},
            "persistence": {"threshold": fs(PERS_THRESHOLD), "direction_preference_if": PERS_DIRECTION},
        },
    }
    calibration = {
        "experiment": FOLDER_NAME,
        "refit_concentration": {"threshold": fs(ct), "direction_preference_if": cd, "correct": cc, "n": len(conc_samples)},
        "refit_persistence": {"threshold": fs(pt), "direction_preference_if": pd_, "correct": pc, "n": len(pers_samples)},
        "frozen_concentration": {"threshold": fs(CONC_THRESHOLD), "direction_preference_if": CONC_DIRECTION},
        "frozen_persistence": {"threshold": fs(PERS_THRESHOLD), "direction_preference_if": PERS_DIRECTION},
        "refit_matches_frozen": (ct, cd) == (CONC_THRESHOLD, CONC_DIRECTION) and (pt, pd_) == (PERS_THRESHOLD, PERS_DIRECTION),
    }
    calibration.update(cal)
    files = {
        "results.json": dumps(results),
        "RESULTS.md": results_md(summ, cal, aud, sanity),
        "calibration.json": dumps(calibration),
        "audit.json": dumps(dict(aud, experiment=FOLDER_NAME)),
        "README.md": readme_md(summ, cal, aud),
    }
    day = build_day_readme(existing_day_readme, day_row(summ))
    return files, day, summ


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def sums_text(folder, generated):
    """Digest list covering every other file in the folder, with generated content overriding disk."""
    entries = {}
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        if name == "SHA256SUMS" or not os.path.isfile(path):
            continue
        with open(path, "rb") as fh:
            entries[name] = sha256_hex(fh.read())
    for name, text in generated.items():
        entries[name] = sha256_hex(text.encode("utf-8"))
    return "".join("%s  %s\n" % (entries[name], name) for name in sorted(entries))


def write_outputs(out_dir, seeds):
    day_path = os.path.join(os.path.dirname(os.path.abspath(out_dir)), "README.md")
    existing = None
    if os.path.isfile(day_path):
        with open(day_path, "r", encoding="utf-8") as fh:
            existing = fh.read()
    files, day, summ = generate_outputs(seeds, existing)
    if not os.path.isdir(out_dir):
        os.mkdir(out_dir)
    for name, text in files.items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    with open(os.path.join(out_dir, "SHA256SUMS"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(sums_text(out_dir, files))
    with open(day_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(day)
    return summ


def _deny(msg):
    sys.stderr.write("DENY: %s\n" % msg)
    return 2


def _symlink_in_path(path):
    absolute = os.path.abspath(path)
    parts = absolute.split(os.sep)
    cur = os.sep
    for part in parts[1:]:
        cur = os.path.join(cur, part)
        if os.path.lexists(cur) and os.path.islink(cur):
            return True
    return False


def check_out(out, tool_dir):
    if _symlink_in_path(out):
        return "symlink in the path"
    target = os.path.realpath(out)
    tool = os.path.realpath(tool_dir)
    if target == tool:
        return "output is the tool folder"
    if target.startswith(tool.rstrip(os.sep) + os.sep):
        return "output is inside the tool folder"
    if tool.startswith(target.rstrip(os.sep) + os.sep):
        return "output is above the tool folder"
    if os.path.lexists(out):
        if not os.path.isdir(out):
            return "output exists and is not a folder"
        if os.listdir(out):
            return "output folder is not empty"
    else:
        parent = os.path.dirname(target)
        if not os.path.isdir(parent):
            return "parent folder does not exist"
    return None


def parse_args(argv):
    if len(argv) == 2 and argv[0] == "--out" and argv[1] != "":
        return argv[1]
    if len(argv) == 1 and argv[0].startswith("--out=") and len(argv[0]) > len("--out="):
        return argv[0][len("--out="):]
    return None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out = parse_args(argv)
    if out is None:
        return _deny("usage: run_experiment.py --out NEW_EMPTY_FOLDER")
    tool_dir = os.path.dirname(os.path.realpath(__file__))
    problem = check_out(out, tool_dir)
    if problem is not None:
        return _deny(problem)
    write_outputs(out, locked_seeds())
    return 0

