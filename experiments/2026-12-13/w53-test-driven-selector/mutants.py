"""Mutation runner: each mutant edits tds.py source in memory; the battery must notice."""
import json
import os
import sys
import types

import test_oracle
import test_tds


def _rd(path, encoding=None, mode="r"):
    with open(path, mode, encoding=encoding) as fh:
        return fh.read()


def _jl(path, encoding="utf-8"):
    return json.loads(_rd(path, encoding=encoding))

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = _rd(os.path.join(HERE, "tds.py"), encoding="utf-8")


def cap(name, old, new):
    return (name, [(old, new)])


MUTANTS = [
    ("delta_with_self_pairs", [("same = sum(s * (s - 1) // 2 for s in sizes)", "same = sum(s * s for s in sizes)"),
                               ("pairs = w * (w - 1) // 2", "pairs = w * w")]),
    ("tiebreak_id_sort", [("def _rep(members, ids):\n    return members[0]", "def _rep(members, ids):\n    return min(members, key=lambda i: ids[i])"),
                          ("def _first(top, classes, ids):\n    return top[0]", "def _first(top, classes, ids):\n    return min(top, key=lambda c: ids[classes[c][0]])")]),
    ("tiebreak_last_position", [("def _rep(members, ids):\n    return members[0]", "def _rep(members, ids):\n    return members[-1]"),
                                ("def _first(top, classes, ids):\n    return top[0]", "def _first(top, classes, ids):\n    return top[-1]")]),
    ("no_strict_gain_ge", [("if not ratio > 1:", "if not ratio >= 1:")]),
    ("empty_suite_accepted", [("if any(len(suite) == 0 for x in items for suite in x[\"outputs\"]):", "if False:")]),
    ("int_accepts_bool", [("return type(x) is int", "return isinstance(x, int)")]),
    ("bool_accepts_int", [("return type(x) is bool", "return type(x) in (bool, int)")]),
    ("bom_stripped", [("        raise Deny(\"bom_rejected\")", "        raw = raw[3:]")]),
    ("snr_ratio_float", [("ratio = soft / hard if", "ratio = float(soft) / float(hard) if")]),
    ("select_score_float", [("total += Fraction(a, k)", "total += a / k")]),
    ("ambiguity_delta_float", [("delta = 1 - Fraction(same, pairs)", "delta = 1 - same / pairs")]),
    ("ambiguity_lt_instead_of_le", [("elif delta > thr:", "elif delta >= thr:")]),
    ("candidate_level_ties", [("n_soft_top = len(top)", "n_soft_top = sum(len(classes[ci]) for ci in top)")]),
    ("pooled_mean", [("    total = Fraction(0)\n    for a, k in zip(counts, sizes):\n        total += Fraction(a, k)\n    return total / (len(sizes) * n)",
                      "    return Fraction(sum(counts), n * sum(sizes))")]),
    ("naive_fraction_str", [("if not _SHAPE.fullmatch(s) or s.split(\"/\")[0] == \"-0\":", "if False:"),
                            ("    num, _, den = s.partition(\"/\")\n    return Fraction(int(num), int(den) if den else 1)", "    return Fraction(s)")]),
    ("minus_zero_accepted", [(" or s.split(\"/\")[0] == \"-0\"", "")]),
    ("nan_string_is_bad_number", [("raise Deny(\"non_finite\")\n    if not", "raise Deny(\"bad_number\")\n    if not")]),
    ("invariant_check_removed", [("if bound is None or ratio < bound or bound < m * m:", "if False:")]),
    ("single_suite_removed", [("    if m == 1:\n        reasons.add(\"single_suite\")", "    if m == 0:\n        reasons.add(\"single_suite\")")]),
    ("estimators_disagree_removed", [("and informative and sw != hw:", "and informative and sw != hw and False:")]),
    ("claim_undefined_ignored", [("(ratio is None or claimed != ratio)", "(ratio is not None and claimed != ratio)")]),
    ("depth_cap_plus_one", [("MAX_DEPTH = 6", "MAX_DEPTH = 7")]),
    ("depth_cap_minus_one", [("MAX_DEPTH = 6", "MAX_DEPTH = 5")]),
    ("byte_cap_plus_one", [("MAX_BYTES = 65536", "MAX_BYTES = 65537")]),
    ("byte_cap_minus_one", [("MAX_BYTES = 65536", "MAX_BYTES = 65535")]),
]
MUTANTS += [
    ("bit_budget_guard_removed", [('if snr_bit_cost(d["m"], zdist) > BIT_BUDGET:', "if False:")]),
    ("bit_budget_plus_one", [("BIT_BUDGET = 1 << 18\n", "BIT_BUDGET = (1 << 18) + 1\n")]),
    ("bit_budget_minus_one", [("BIT_BUDGET = 1 << 18\n", "BIT_BUDGET = (1 << 18) - 1\n")]),
    ("bit_cost_ignores_denominator", [("max(mu.numerator.bit_length(), mu.denominator.bit_length())", "mu.numerator.bit_length()")]),
    ("big_bits_plus_one", [("BIG_BITS = 13000\n", "BIG_BITS = 13001\n")]),
    ("big_bits_minus_one", [("BIG_BITS = 13000\n", "BIG_BITS = 12999\n")]),
    ("big_bits_ignores_denominator", [(" or q.denominator.bit_length() > BIG_BITS", "")]),
    ("depth_escape_ignored", [(r'elif ch == "\\":', "elif False:")]),
    ("depth_strings_ignored", [("in_str = True", "in_str = False")]),
    ("depth_unclosed_string_not_reread", [("if i == n and in_str:", "if False:")]),
]
for const, val in (("CAP_N", 64), ("CAP_W", 64), ("CAP_M_SNR", 1000), ("CAP_M_GRID", 64),
                   ("CAP_TESTS", 16), ("CAP_Z", 64), ("CAP_STR", 64)):
    MUTANTS.append(("%s_plus_one" % const.lower(), [("%s = %d\n" % (const, val), "%s = %d\n" % (const, val + 1))]))
    MUTANTS.append(("%s_minus_one" % const.lower(), [("%s = %d\n" % (const, val), "%s = %d\n" % (const, val - 1))]))
for part, old in (("numerator", '_RATIONAL = re.compile(r"-?(0|[1-9][0-9]{0,29})'), ("denominator", '(/[1-9][0-9]{0,29})?")')):
    MUTANTS.append(("digits_%s_plus_one" % part, [(old, old.replace("{0,29}", "{0,30}"))]))
    MUTANTS.append(("digits_%s_minus_one" % part, [(old, old.replace("{0,29}", "{0,28}"))]))


def load(edits):
    src = SRC
    for old, new in edits:
        if src.count(old) != 1:
            return None
        src = src.replace(old, new)
    mod = types.ModuleType("tds_mutant")
    exec(compile(src, "tds_mutant", "exec"), mod.__dict__)
    return mod


def battery(mod):
    """Return the first failing check name, or None when every check is green."""
    bad = test_tds.run_cases(mod, skip=("latency/",))
    if bad:
        return "case " + bad[0]
    if not test_tds.depth_checks(mod):
        return "depth corpus"
    if not test_tds.injection_checks(mod):
        return "injection"
    if test_oracle.o1_disagreements(mod, test_oracle.o1_cases()[:60]):
        return "O1 subset"
    if test_oracle.o2_disagreements(mod, test_oracle.o2_cases()[::20]):
        return "O2 subset"
    return None


def classify(edits):
    try:
        mod = load(edits)
    except SyntaxError:
        return "CRASH"
    if mod is None:
        return "RUNNER_ERROR"
    try:
        hit = battery(mod)
    except Exception as exc:
        return "KILLED_BY_EXCEPTION " + type(exc).__name__
    return "SURVIVED" if hit is None else "KILLED " + hit


def main():
    tally = {"KILLED": 0, "SURVIVED": 0, "CRASH": 0, "RUNNER_ERROR": 0, "KILLED_BY_EXCEPTION": 0}
    control = classify([])
    print("control (unmutated): %s" % control)
    for name, edits in MUTANTS:
        res = classify(edits)
        tally[res.split(" ")[0]] += 1
        print("%-34s %s" % (name, res))
    probe = classify([("anchor text that is absent", "x")])
    print("self-check absent-anchor probe: %s" % probe)
    print("mutants: %d total, %d killed by assertion, %d killed by exception, %d survived, %d crash, %d runner_error, 0 timeout"
          % (len(MUTANTS), tally["KILLED"], tally["KILLED_BY_EXCEPTION"], tally["SURVIVED"], tally["CRASH"], tally["RUNNER_ERROR"]))
    ok = (control == "SURVIVED" and tally["KILLED"] == len(MUTANTS) and probe == "RUNNER_ERROR")
    print("mutation verdict: %s" % ("all killed, control survives" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
