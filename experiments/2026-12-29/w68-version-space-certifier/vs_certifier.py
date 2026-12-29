#!/usr/bin/env python3
"""Clean-room version-space certifier for w68-version-space-certifier.
Idea only from arXiv 2612.38138 (CC BY 4.0); not a reproduction. Stdlib only.
The oracle sees only the fixed grammar, the demonstrations and the target.
It never sees the true rule or the regime.
"""
import hashlib
import itertools
import json
import os
import random
import sys
from fractions import Fraction

NF = 4
CTX = list(itertools.product((0, 1), repeat=NF))
HERE = os.path.dirname(os.path.abspath(__file__))
SEED_MAX = 2147483647
TASKS_MIN, TASKS_MAX = 30, 900
K_MIN, K_MAX = 1, 8
H1_MIN = Fraction(3, 5)
H2_MIN = Fraction(1, 10)
GROUP_MIN = 100
LOCKED_TASKS, LOCKED_K, LOCKED_REGIME = 900, 4, "out"
RESULT_FILES = ("results.json", "demo.out", "SHA256SUMS", "README.md")


def grammar():
    progs = [("const", 0), ("const", 1)]
    lits = [(i, s) for i in range(NF) for s in (0, 1)]
    for (i, s) in lits:
        progs.append(("lit", (i, s)))
    for a, b in itertools.combinations(lits, 2):
        if a[0] != b[0]:
            progs.append(("and2", (a, b)))
    return progs


G = grammar()


def lit_val(lit, x):
    i, s = lit
    return 1 if x[i] == s else 0


def run_prog(p, x):
    kind, arg = p
    if kind == "const":
        return arg
    if kind == "lit":
        return lit_val(arg, x)
    a, b = arg
    return lit_val(a, x) and lit_val(b, x)


def rule_in(rng):
    return ("prog", rng.choice(G))


def rule_out(rng):
    """(a AND b) OR (c AND d), one literal per feature, negated with probability 1/2."""
    feats = rng.sample(range(NF), 4)
    lits = tuple((i, rng.randrange(2)) for i in feats)
    return ("or_of_ands", (lits, rng.randrange(2)))


def draw_rule(rng, regime):
    if regime == "out":
        return rule_out(rng)
    return rule_in(rng)


def truth(rule, x):
    kind, arg = rule
    if kind == "prog":
        return run_prog(arg, x)
    if kind == "xor":  # fixture only, never drawn by either regime
        i, j = arg
        return x[i] ^ x[j]
    (a, b, c, d), flip = arg
    base = 1 if ((lit_val(a, x) and lit_val(b, x)) or (lit_val(c, x) and lit_val(d, x))) else 0
    return base ^ flip


def polarity_of(rule):
    if rule[0] != "or_of_ands":
        return None
    return "negated" if rule[1][1] else "base"


def version_space(demos):
    return [p for p in G if all(run_prog(p, x) == y for x, y in demos)]


def oracle(demos, target):
    vs = version_space(demos)
    if not vs:
        return "HOLD", None, 0
    outs = {run_prog(p, target) for p in vs}
    if len(outs) == 1:
        return "CERTIFIED", outs.pop(), len(vs)
    return "HOLD", None, len(vs)


def hamming(a, b):
    return sum(1 for u, v in zip(a, b) if u != v)


def nearest_copy_accuracy(demos, target, y):
    """Exact expected accuracy of copying one uniformly drawn nearest demonstration."""
    best = min(hamming(x, target) for x, _ in demos)
    near = [lab for x, lab in demos if hamming(x, target) == best]
    return Fraction(sum(1 for lab in near if lab == y), len(near))


def frequent_label_accuracy(demos, y):
    """Most frequent demonstration label; equal counts score 1/2."""
    ones = sum(1 for _, lab in demos if lab == 1)
    zeros = len(demos) - ones
    if ones == zeros:
        return Fraction(1, 2)
    pick = 1 if ones > zeros else 0
    return Fraction(1) if pick == y else Fraction(0)


def new_group():
    return dict(tasks=0, targets=0, cert=0, cert_correct=0, cert_wrong=0, hold=0,
                empty_vs=0, split=0, split_exp_wrong=Fraction(0),
                near_acc=Fraction(0), freq_acc=Fraction(0))


def run(seed, tasks, k, regime):
    if regime not in ("in", "out"):
        raise ValueError(regime)
    rng = random.Random(seed)
    groups = {"all": new_group(), "base": new_group(), "negated": new_group()}
    for _ in range(tasks):
        rule = draw_rule(rng, regime)
        pol = polarity_of(rule)
        touched = [groups["all"]] + ([groups[pol]] if pol else [])
        for g in touched:
            g["tasks"] += 1
        demos_x = rng.sample(CTX, k)
        demos = [(x, truth(rule, x)) for x in demos_x]
        vs = version_space(demos)
        for target in CTX:
            if target in demos_x:
                continue
            y = truth(rule, target)
            v, pred, nvs = oracle(demos, target)
            for g in touched:
                g["targets"] += 1
            if v == "CERTIFIED":
                wrong = int(pred != y)
                na = nearest_copy_accuracy(demos, target, y)
                fa = frequent_label_accuracy(demos, y)
                for g in touched:
                    g["cert"] += 1
                    g["cert_wrong"] += wrong
                    g["cert_correct"] += 1 - wrong
                    g["near_acc"] += na
                    g["freq_acc"] += fa
                continue
            for g in touched:
                g["hold"] += 1
            if nvs == 0:
                for g in touched:
                    g["empty_vs"] += 1
            else:
                err = Fraction(sum(1 for p in vs if run_prog(p, target) != y), len(vs))
                for g in touched:
                    g["split"] += 1
                    g["split_exp_wrong"] += err
    return groups


def ratio(a, b):
    if b == 0:
        return None
    return Fraction(a, b)


def verdicts(g):
    h1 = ratio(g["cert_correct"], g["cert"])
    null_wrong = ratio(g["split_exp_wrong"], g["split"])
    cert_wrong = ratio(g["cert_wrong"], g["cert"])
    h2 = None if (null_wrong is None or cert_wrong is None) else null_wrong - cert_wrong
    if g["cert"] < GROUP_MIN or g["split"] < GROUP_MIN:
        return h1, h2, null_wrong, "INCONCLUSIVE", "INCONCLUSIVE"
    v1 = "HELD" if h1 >= H1_MIN else "FAILED"
    v2 = "HELD" if h2 >= H2_MIN else "FAILED"
    return h1, h2, null_wrong, v1, v2


def fs(x):
    if x is None:
        return "n/a"
    x = Fraction(x)
    return f"{x.numerator}/{x.denominator}"


def group_report(g):
    h1, h2, null_wrong, v1, v2 = verdicts(g)
    return {
        "tasks": g["tasks"],
        "targets": g["targets"],
        "certified": g["cert"],
        "certified_correct": g["cert_correct"],
        "certified_wrong": g["cert_wrong"],
        "hold": g["hold"],
        "empty_version_space": g["empty_vs"],
        "disagreement": g["split"],
        "correct_share_among_certified": fs(h1),
        "wrong_share_among_certified": fs(ratio(g["cert_wrong"], g["cert"])),
        "forced_null_expected_wrong_share_on_disagreement": fs(null_wrong),
        "h2_gap": fs(h2),
        "baseline_nearest_demonstration_copy_accuracy_on_certified": fs(ratio(g["near_acc"], g["cert"])),
        "baseline_most_frequent_demonstration_label_accuracy_on_certified": fs(ratio(g["freq_acc"], g["cert"])),
    }


def build_results(seed, tasks, k, regime):
    groups = run(seed, tasks, k, regime)
    a = groups["all"]
    _, _, _, v1, v2 = verdicts(a)
    out = {
        "seed": seed, "tasks": tasks, "k": k, "regime": regime, "grammar_size": len(G),
        "overall": group_report(a),
        "h1_threshold": fs(H1_MIN), "h1_verdict": v1,
        "h2_threshold": fs(H2_MIN), "h2_verdict": v2,
    }
    if regime == "out":
        out["polarity"] = {"base": group_report(groups["base"]),
                           "negated": group_report(groups["negated"])}
    else:
        out["polarity"] = {"base": "n/a", "negated": "n/a",
                           "note": "not applicable: regime in draws grammar programs, which have no polarity"}
    return out


def results_text(res):
    return json.dumps(res, indent=2, sort_keys=True) + "\n"


def demo_text(res):
    o = res["overall"]
    lines = [
        f"seed={res['seed']} tasks={res['tasks']} k={res['k']} regime={res['regime']} grammar={res['grammar_size']}",
        f"targets={o['targets']}",
        f"oracle certified={o['certified']} certified_correct={o['certified_correct']} certified_wrong={o['certified_wrong']} hold={o['hold']}",
        f"hold split: empty_version_space={o['empty_version_space']} disagreement={o['disagreement']}",
        f"correct share among certified: {o['correct_share_among_certified']}",
        f"wrong share among certified: {o['wrong_share_among_certified']}",
        f"forced null expected wrong share on disagreement targets: {o['forced_null_expected_wrong_share_on_disagreement']} (n={o['disagreement']})",
        f"H1 correct share among certified: {o['correct_share_among_certified']} threshold {res['h1_threshold']} verdict {res['h1_verdict']}",
        f"H2 forced-null disagreement wrong share minus certified wrong share: {o['h2_gap']} threshold {res['h2_threshold']} verdict {res['h2_verdict']}",
        f"baseline nearest demonstration copy, expected accuracy on certified targets: {o['baseline_nearest_demonstration_copy_accuracy_on_certified']}",
        f"baseline most frequent demonstration label, expected accuracy on certified targets: {o['baseline_most_frequent_demonstration_label_accuracy_on_certified']}",
    ]
    for pol in ("base", "negated"):
        p = res["polarity"][pol]
        if isinstance(p, str):
            lines.append(f"polarity {pol}: n/a (regime in has no polarity)")
        else:
            lines.append(
                f"polarity {pol}: tasks={p['tasks']} certified={p['certified']} disagreement={p['disagreement']}"
                f" correct_share_among_certified={p['correct_share_among_certified']}"
                f" certified_wrong_share={p['wrong_share_among_certified']}"
                f" forced_null_disagreement_wrong_share={p['forced_null_expected_wrong_share_on_disagreement']}"
                f" h2_gap={p['h2_gap']}"
                f" nearest_copy={p['baseline_nearest_demonstration_copy_accuracy_on_certified']}"
                f" most_frequent_label={p['baseline_most_frequent_demonstration_label_accuracy_on_certified']}")
    return "\n".join(lines) + "\n"


def locked_seed(prereg_bytes):
    inner = hashlib.sha256(prereg_bytes).hexdigest()
    seed = (int(hashlib.sha256(("w68-version-space-certifier:" + inner).encode("ascii")).hexdigest(), 16) % SEED_MAX) + 1
    return 68002 if seed == 68001 else seed


class Deny(Exception):
    """Raised for malformed input."""


def deny(msg):
    raise Deny(msg)


def parse_int(name, text, lo, hi, multiple=None):
    if text == "" or any(c not in "0123456789" for c in text):
        deny(f"{name} must be ASCII digits")
    if len(text) > 1 and text[0] == "0":
        deny(f"{name} has a leading zero")
    if len(text) > 10:
        deny(f"{name} out of range")
    val = int(text)
    if val < lo or val > hi:
        deny(f"{name} out of range")
    if multiple and val % multiple:
        deny(f"{name} must be a multiple of {multiple}")
    return val


VALUE_FLAGS = ("--seed", "--tasks", "--k", "--regime", "--oracle", "--out")


def parse_args(argv):
    opts = {}
    i = 0
    while i < len(argv):
        flag = argv[i]
        if flag not in VALUE_FLAGS:
            deny("unknown argument")
        if flag in opts:
            deny("repeated flag")
        if i + 1 >= len(argv):
            deny("missing value")
        opts[flag] = argv[i + 1]
        i += 2
    seed = parse_int("--seed", opts["--seed"], 1, SEED_MAX) if "--seed" in opts else 68001
    tasks = parse_int("--tasks", opts["--tasks"], TASKS_MIN, TASKS_MAX, 3) if "--tasks" in opts else 300
    k = parse_int("--k", opts["--k"], K_MIN, K_MAX) if "--k" in opts else 4
    regime = opts.get("--regime", "in")
    if regime not in ("in", "out"):
        deny("bad regime")
    orc = opts.get("--oracle", "measured")
    if orc not in ("measured", "unmeasured"):
        deny("bad oracle")
    return seed, tasks, k, regime, orc, opts.get("--out")


def check_out_dir(path):
    if path == "":
        deny("empty --out")
    p = os.path.abspath(path)
    tool = HERE
    if p == tool or p.startswith(tool + os.sep) or tool.startswith(p.rstrip(os.sep) + os.sep) or os.path.dirname(p) == p:
        deny("--out must not be the tool folder, inside it, or above it")
    # every existing component, including parents, must not be a symlink
    cur = os.sep
    for part in p.split(os.sep):
        if not part:
            continue
        cur = os.path.join(cur, part)
        if os.path.islink(cur):
            deny("--out path has a symlink")
    if os.path.lexists(p):
        if not os.path.isdir(p):
            deny("--out exists and is not a folder")
        if os.listdir(p):
            deny("--out folder is not empty")
        return p, False
    parent = os.path.dirname(p)
    if not os.path.isdir(parent):
        deny("--out parent folder missing")
    return p, True


def main(argv):
    try:
        seed, tasks, k, regime, orc, out = parse_args(argv)
        out_info = check_out_dir(out) if out is not None else None
    except Deny as e:
        sys.stderr.write(f"DENY {e}\n")
        return 2
    if orc == "unmeasured":
        sys.stdout.write("HOLD\n")
        return 1
    res = build_results(seed, tasks, k, regime)
    demo = demo_text(res)
    if out_info is not None:
        p, create = out_info
        if create:
            os.mkdir(p)
        with open(os.path.join(p, "demo.out"), "w", encoding="utf-8") as f:
            f.write(demo)
        with open(os.path.join(p, "results.json"), "w", encoding="utf-8") as f:
            f.write(results_text(res))
    sys.stdout.write(demo)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
