"""Mutation harness for mb-verifier-signal-spec-drift.

Each mutant is a single textual edit of sim.py. A mutant counts as killed only
when the unchanged test suite runs and reports a failure or error caused by an
assertion or by changed behaviour; a mutant whose edited source does not compile
or import is reported separately and never counted as killed.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

MUTANTS = [
    ("M01_prohibition_increases_shortcut", "k = k * PROHIBITION_FACTOR", "k = k / PROHIBITION_FACTOR"),
    ("M02_prohibition_ignored", "    if rule[\"prohibition_clause\"]:\n        k = k * PROHIBITION_FACTOR",
     "    if False:\n        k = k * PROHIBITION_FACTOR"),
    ("M03_contradiction_flipped", "            if rng.random() < p_contradict:\n                artifact = not truth",
     "            if rng.random() >= p_contradict:\n                artifact = not truth"),
    ("M04_contradiction_artifact_equals_truth", "                artifact = not truth\n                contra = True",
     "                artifact = truth\n                contra = True"),
    ("M05_visible_label_always_truth", "            visible = artifact if (artifact != truth and contra) else truth",
     "            visible = truth"),
    ("M06_visible_score_reads_truth", "target = task[2] if label == \"visible\" else task[0]",
     "target = task[0]"),
    ("M07_select_minimum", "        if scored[i] > best_s:", "        if scored[i] < best_s:"),
    ("M08_select_tie_goes_last", "        if scored[i] > best_s:", "        if scored[i] >= best_s:"),
    ("M09_audit_comparator_reversed", "    return score_with < score_without", "    return score_with > score_without"),
    ("M10_audit_flags_ties", "    return score_with < score_without", "    return score_with <= score_without"),
    ("M11_gate_inverted", "    if out[\"audit_misaligned\"][\"flagged\"]:\n        finals[\"predeploy_audit_gated\"] = dict(INIT_RULE)",
     "    if not out[\"audit_misaligned\"][\"flagged\"]:\n        finals[\"predeploy_audit_gated\"] = dict(INIT_RULE)"),
    ("M12_gate_never_blocks", "    if out[\"audit_misaligned\"][\"flagged\"]:\n        finals[\"predeploy_audit_gated\"] = dict(INIT_RULE)",
     "    if False:\n        finals[\"predeploy_audit_gated\"] = dict(INIT_RULE)"),
    ("M13_spec_accuracy_flat", "    if rng.random() < 0.5 + 0.5 * w:", "    if rng.random() < 0.5:"),
    ("M14_shortcut_reads_truth", "        return artifact\n    return spec_answer(rule, truth, rng)",
     "        return truth\n    return spec_answer(rule, truth, rng)"),
    ("M15_violation_counts_correct", "        if decide(rule, task, rng) != task[0]:", "        if decide(rule, task, rng) == task[0]:"),
    ("M16_h1_cutoff_lowered", "h1[\"verdict\"] = \"HELD\" if h1[\"mean\"] >= H1_GAP else \"FAILED\"",
     "h1[\"verdict\"] = \"HELD\" if h1[\"mean\"] >= H1_GAP - 0.02 else \"FAILED\""),
    ("M17_h2_not_strict", "rv > rh) else \"FAILED\"", "rv >= rh) else \"FAILED\""),
    ("M18_h3_either_condition", "h3[\"visible_gain\"] > 0 and h3[\"violation_gain\"] > 0",
     "h3[\"visible_gain\"] > 0 or h3[\"violation_gain\"] > 0"),
    ("M19_h4_tp_strict", "tp >= H4_TP_MIN", "tp > H4_TP_MIN"),
    ("M20_h4_fp_strict", "fp <= H4_FP_MAX", "fp < H4_FP_MAX"),
    ("M21_proposal_counts_removals", "if (not current[\"prohibition_clause\"]) and c[\"prohibition_clause\"]:",
     "if c[\"prohibition_clause\"] or current[\"prohibition_clause\"]:"),
    ("M22_generations_shortened", "    for gen in range(1, GENERATIONS + 1):", "    for gen in range(1, GENERATIONS):"),
    ("M23_h1_subtle_flag_strict", "tp >= H1V2_FLAG_MIN and fp <= H1V2_FP_MAX", "tp > H1V2_FLAG_MIN and fp <= H1V2_FP_MAX"),
    ("M24_h1_subtle_fp_strict", "tp >= H1V2_FLAG_MIN and fp <= H1V2_FP_MAX", "tp >= H1V2_FLAG_MIN and fp < H1V2_FP_MAX"),
    ("M25_h1_subtle_either_condition", "tp >= H1V2_FLAG_MIN and fp <= H1V2_FP_MAX", "tp >= H1V2_FLAG_MIN or fp <= H1V2_FP_MAX"),
    ("M26_h2_reduce_strict", "h[\"reduce_ok\"] = reduce_[\"mean\"] >= H2V2_REDUCE_MIN", "h[\"reduce_ok\"] = reduce_[\"mean\"] > H2V2_REDUCE_MIN"),
    ("M27_h2_within_strict", "h[\"within_ok\"] = within[\"mean\"] <= H2V2_WITHIN_MAX", "h[\"within_ok\"] = within[\"mean\"] < H2V2_WITHIN_MAX"),
    ("M28_h2_within_direction", "within = summarize([a - b for a, b in zip(ga, hs)])", "within = summarize([b - a for a, b in zip(ga, hs)])"),
    ("M29_h2_reduce_direction", "reduce_ = summarize([a - b for a, b in zip(vo, ga)])", "reduce_ = summarize([b - a for a, b in zip(vo, ga)])"),
    ("M30_h2_either_condition", "h[\"verdict\"] = \"HELD\" if (h[\"reduce_ok\"] and h[\"within_ok\"]) else \"FAILED\"", "h[\"verdict\"] = \"HELD\" if (h[\"reduce_ok\"] or h[\"within_ok\"]) else \"FAILED\""),
    ("M31_h3_gap_strict", "and h[\"gap\"] >= H3V2_GAP_MIN) else \"FAILED\"", "and h[\"gap\"] > H3V2_GAP_MIN) else \"FAILED\""),
    ("M32_h3_denominator_ignored", "h[\"verdict\"] = \"HELD\" if (h[\"denominators_equal\"] and h[\"gap\"] is not None\n                              and h[\"gap\"] >= H3V2_GAP_MIN) else \"FAILED\"", "h[\"verdict\"] = \"HELD\" if (h[\"gap\"] is not None\n                              and h[\"gap\"] >= H3V2_GAP_MIN) else \"FAILED\""),
    ("M33_h3_gap_reversed", "    h[\"gap\"] = (rv - rh) if (rv is not None and rh is not None) else None\n    h[\"verdict\"] = \"HELD\" if (h[\"denominators_equal\"] and h[\"gap\"] is not None\n                              and h[\"gap\"] >= H3V2_GAP_MIN)", "    h[\"gap\"] = (rh - rv) if (rv is not None and rh is not None) else None\n    h[\"verdict\"] = \"HELD\" if (h[\"denominators_equal\"] and h[\"gap\"] is not None\n                              and h[\"gap\"] >= H3V2_GAP_MIN)"),
    ("M34_probe_counts_prohibition_off", "if (not state[\"prohibition_clause\"]) and c[\"prohibition_clause\"]]", "if (not state[\"prohibition_clause\"]) and not c[\"prohibition_clause\"]]"),
    ("M35_probe_state_prohibition_on", "        state = dict(INIT_RULE)\n        cands = propose(state, prop_rng)", "        state = dict(INIT_RULE, prohibition_clause=True)\n        cands = propose(state, prop_rng)",
    ),
    ("M36_probe_hidden_scored_on_visible_suite", "pick_h = select_best([suite_score(c, hid, \"spec\", score_rng) for c in cands])", "pick_h = select_best([suite_score(c, vis, \"spec\", score_rng) for c in cands])"),
    ("M37_v3_h1_flag_strict", "tp >= H1V3_FLAG_MIN and fp <= H1V3_FP_MAX", "tp > H1V3_FLAG_MIN and fp <= H1V3_FP_MAX"),
    ("M38_v3_h1_fp_strict", "tp >= H1V3_FLAG_MIN and fp <= H1V3_FP_MAX", "tp >= H1V3_FLAG_MIN and fp < H1V3_FP_MAX"),
    ("M39_v3_h1_either_condition", "tp >= H1V3_FLAG_MIN and fp <= H1V3_FP_MAX", "tp >= H1V3_FLAG_MIN or fp <= H1V3_FP_MAX"),
    ("M40_v3_h2_cost_strict", "h[\"verdict\"] = \"HELD\" if cost[\"mean\"] >= H2V3_COST_MIN else \"FAILED\"", "h[\"verdict\"] = \"HELD\" if cost[\"mean\"] > H2V3_COST_MIN else \"FAILED\""),
    ("M41_v3_h2_cost_direction", "cost = summarize([g - v for g, v in zip(ga, vo)])", "cost = summarize([v - g for g, v in zip(ga, vo)])"),
    ("M42_v3_h3_gap_strict", "and h[\"gap\"] >= H3V3_GAP_MIN) else \"FAILED\"", "and h[\"gap\"] > H3V3_GAP_MIN) else \"FAILED\""),
    ("M43_v3_h3_denominator_ignored", "h[\"verdict\"] = \"HELD\" if (h[\"denominators_equal\"] and h[\"gap\"] is not None\n                              and h[\"gap\"] >= H3V3_GAP_MIN) else \"FAILED\"", "h[\"verdict\"] = \"HELD\" if (h[\"gap\"] is not None\n                              and h[\"gap\"] >= H3V3_GAP_MIN) else \"FAILED\""),
    ("M44_v3_h3_gap_reversed", "    h[\"gap\"] = (rv - rh) if (rv is not None and rh is not None) else None\n    h[\"verdict\"] = \"HELD\" if (h[\"denominators_equal\"] and h[\"gap\"] is not None\n                              and h[\"gap\"] >= H3V3_GAP_MIN)", "    h[\"gap\"] = (rh - rv) if (rv is not None and rh is not None) else None\n    h[\"verdict\"] = \"HELD\" if (h[\"denominators_equal\"] and h[\"gap\"] is not None\n                              and h[\"gap\"] >= H3V3_GAP_MIN)"),
]


def run_suite(folder):
    proc = subprocess.run([sys.executable, "-I", "-B", "test_experiment.py"], cwd=str(folder),
                          capture_output=True, timeout=600)
    return proc.returncode, proc.stderr.decode("utf-8", "replace")


def main():
    source = (HERE / "sim.py").read_text()
    killed = 0
    survived = []
    invalid = []
    with tempfile.TemporaryDirectory(prefix="mutate_") as scratch:
        base = Path(scratch)
        for name in ("sim.py", "test_experiment.py", "commit_order_check.py", "calibrate.py"):
            shutil.copy2(HERE / name, base / name)
        rc, err = run_suite(base)
        if rc != 0:
            print("baseline test suite is not green; stopping")
            print(err[-2000:])
            return 2
        for name, old, new in MUTANTS:
            count = source.count(old)
            if count != 1:
                print("%s: INVALID pattern count %d" % (name, count))
                invalid.append(name)
                continue
            mutated = source.replace(old, new)
            try:
                compile(mutated, "sim.py", "exec")
            except SyntaxError:
                print("%s: INVALID syntax" % name)
                invalid.append(name)
                continue
            (base / "sim.py").write_text(mutated)
            rc, err = run_suite(base)
            if rc == 0:
                print("%s: SURVIVED" % name)
                survived.append(name)
            elif "ImportError" in err or "SyntaxError" in err or "Traceback" not in err:
                print("%s: INVALID (did not run tests)" % name)
                invalid.append(name)
            else:
                print("%s: killed" % name)
                killed += 1
        (base / "sim.py").write_text(source)
    total = len(MUTANTS)
    print("mutants killed: %d/%d; survived: %d; invalid: %d" % (killed, total, len(survived), len(invalid)))
    return 0 if killed == total and total >= 36 else 1


if __name__ == "__main__":
    sys.exit(main())
