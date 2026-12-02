"""Targeted mutants, applied in memory only; no file on disk is edited.

Each mutated source replaces one module (decision_gate or this runner) inside a
child `python3 -B` that runs test_decision_gate. The child prints a load marker
`LOAD-MARKER <mutant>` only after the mutated module is the one the tests
import. Verdicts, counted separately: KILLED-behaviour (a test assertion
failed), CRASH (load failure, missing load marker, or test errors only; not a
kill), TIMEOUT (on_expiry DENY; not a kill), SURVIVED. The runner first
confirms the unmutated suite passes (the control) and exits 2 otherwise. Exit
0 only when every mutant is KILLED-behaviour. A crash or timeout is never a
kill.
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
LOAD_FAILED = 97

REQUIRED = ("flip_base_rate", "ignore_run_reversal", "form_only_in_b", "tolerance_loosened",
            "tie_passes", "margin_one", "b_scores_best_type", "argmax_tie_last",
            "casefold_system", "reversal_ignores_task", "tie_counts_as_reversal",
            "bool_as_number", "nan_accepted", "str_subclass_key", "range_before_type",
            "key_compare_before_type", "sum_rule_on_boolean", "table_compare_counts_only",
            "on_expiry_unchecked", "timeout_counts_as_kill", "crash_counts_as_kill")

G = "decision_gate"
MUTANTS = [
    ("flip_base_rate", G,
     "        if counts[opt] > counts[best]:\n",
     "        if counts[opt] < counts[best]:\n"),
    ("ignore_run_reversal", G,
     "    if in_reversal(run, world):\n",
     "    if False:\n"),
    ("form_only_in_b", G,
     "    task = world[\"tasks\"][run[\"task\"]]\n    used_err =",
     "    return arm_a(run, world)\n    task = world[\"tasks\"][run[\"task\"]]\n    used_err ="),
    ("tolerance_loosened", G,
     "CHOICE_SUM_TOL = 1e-06\n",
     "CHOICE_SUM_TOL = 1e-03\n"),
    ("tie_passes", G,
     "TIE_PASSES = False\n",
     "TIE_PASSES = True\n"),
    ("margin_one", G,
     "    if used_err > base_err:\n",
     "    if used_err > base_err + 1:\n"),
    ("b_scores_best_type", G,
     "    used_err = error_count(decisions(run[run[\"uses\"]], task), task)\n",
     "    used_err = min(error_count(decisions(run[q], task), task) for q in QTYPES)\n"),
    ("argmax_tie_last", G,
     "        if probs[opt] > probs[best]:\n",
     "        if probs[opt] >= probs[best]:\n"),
    ("casefold_system", G,
     "        if other[\"system\"] != run[\"system\"]:\n",
     "        if other[\"system\"].casefold() != run[\"system\"].casefold():\n"),
    ("reversal_ignores_task", G,
     "        if other[\"task\"] != run[\"task\"]:\n            continue\n",
     "        if False:\n            continue\n"),
    ("tie_counts_as_reversal", G,
     "        if theirs != TIE and theirs != mine:\n",
     "        if theirs != mine:\n"),
    ("bool_as_number", G,
     "    if type(value) is int:\n",
     "    if isinstance(value, int):\n"),
    ("nan_accepted", G,
     "    if not math.isfinite(value):\n",
     "    if False:\n"),
    ("str_subclass_key", G,
     "        if type(k) is not str:\n            raise Deny(\"bad_type\", \"%s has an option key",
     "        if not isinstance(k, str):\n            raise Deny(\"bad_type\", \"%s has an option key"),
    ("range_before_type", G,
     "    \"\"\"Exactly int or float, finite, in [0, 1]. Type first: nothing else is compared.\"\"\"\n",
     "    if value < 0 or value > 1:\n        raise Deny(\"out_of_range\", \"%s is outside [0, 1]\" % where)\n"),
    ("key_compare_before_type", G,
     "    keys = list(answer)\n",
     "    keys = list(answer)\n    if set(keys) != set(options):\n"
     "        raise Deny(\"bad_options\", \"%s must name exactly the task's options\" % where)\n"),
    ("sum_rule_on_boolean", G,
     "    if qtype == CHOICE:\n",
     "    if True:\n"),
    ("table_compare_counts_only", G,
     "    \"\"\"Row-by-row, three-column compare over the union of run ids.\"\"\"\n",
     "    return [] if verdict_counts(observed) == verdict_counts(declared) else [\"verdict counts differ\"]\n"),
    ("on_expiry_unchecked", G,
     "    if TIMEOUT[\"on_expiry\"] not in ON_EXPIRY_ACCEPTED:\n",
     "    if False:\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED-behaviour\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED-behaviour\"\n"),
    ("b_scores_choice_always", G,
     "    used_err = error_count(decisions(run[run[\"uses\"]], task), task)\n",
     "    used_err = error_count(decisions(run[CHOICE], task), task)\n"),
    ("a_scores_decisions", G,
     "    return PASS, \"well_formed\"\n",
     "    return arm_b(run, world)\n"),
    ("class_order_swap", G,
     "CLASS_ORDER = (\"below_base_rate\", \"at_base_rate\", \"type_reversal\", ",
     "CLASS_ORDER = (\"type_reversal\", \"below_base_rate\", \"at_base_rate\", "),
    ("class_ignores_task", G,
     " or other[\"task\"] != run[\"task\"]:\n",
     ":\n"),
    ("class_tie_rule_flip", G,
     "    if used_hits == base_hits:\n        found.add(\"at_base_rate\")\n",
     "    if False:\n        found.add(\"at_base_rate\")\n"),
    ("base_tie_last", G,
     "        if counts[opt] > counts[best]:\n",
     "        if counts[opt] >= counts[best]:\n"),
    ("tolerance_tightened", G,
     "        if abs(total - 1.0) > CHOICE_SUM_TOL:\n",
     "        if total != 1.0:\n"),
    ("range_upper_open_float", G,
     "    if value < 0.0 or value > 1.0:\n",
     "    if value < 0.0 or value >= 1.0:\n"),
    ("range_lower_open_int", G,
     "        if value < 0 or value > 1:\n",
     "        if value <= 0 or value > 1:\n"),
    ("options_unchecked", G,
     "    if sorted(keys) != sorted(options):\n",
     "    if False:\n"),
    ("items_unchecked", G,
     "    if sorted(obj) != sorted(want):\n",
     "    if False:\n"),
    ("duplicate_run_id_passes", G,
     "        if rid in ids:\n",
     "        if False:\n"),
    ("gate_exit_on_mismatch", G,
     "    return text, (0 if ok else 1)\n",
     "    return text, 0\n"),
    ("gate_same_ids_off", G,
     "    for key in sorted(set(declared) | set(observed)):\n",
     "    for key in sorted(set(declared) & set(observed)):\n"),
    ("gate_ignores_class", G,
     "        elif observed[key] != declared[key]:\n",
     "        elif observed[key][1:] != declared[key][1:]:\n"),
    ("deny_exit_one", G,
     "        sys.stderr.write(\"DENY %s: %s\\n\" % (exc.code, detail))\n        return 2\n",
     "        sys.stderr.write(\"DENY %s: %s\\n\" % (exc.code, detail))\n        return 1\n"),
    ("pin_check_off", G,
     "        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:\n",
     "        if len(data) != size:\n"),
    ("size_cap_off", G,
     "    if len(data) > MAX_FILE_BYTES:\n",
     "    if len(data) > MAX_FILE_BYTES + 1:\n"),
    ("depth_cap_off", G,
     "            if depth > MAX_JSON_DEPTH:\n",
     "            if depth > MAX_JSON_DEPTH + 1:\n"),
    ("run_cap_off", G,
     "    if len(runs_in) > MAX_RUNS:\n",
     "    if len(runs_in) > MAX_RUNS + 1:\n"),
]

RUNNER = r"""
import io, json, sys, types, unittest
target, path, name = sys.argv[1], sys.argv[2], sys.argv[3]
src = sys.stdin.read()
try:
    mod = types.ModuleType(target)
    mod.__file__ = path
    sys.modules[target] = mod
    exec(compile(src, target + "_mutant", "exec"), mod.__dict__)
    import test_decision_gate
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_decision_gate, target, None) is not mod:
    sys.exit(97)
print("LOAD-MARKER " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_decision_gate))
print(json.dumps({"failures": len(res.failures), "errors": len(res.errors),
                  "failed": sorted(t.id().rsplit(".", 1)[1] for t, _ in res.failures),
                  "errored": sorted(t.id().rsplit(".", 1)[1] for t, _ in res.errors)}))
"""


def is_killed(verdict):
    return verdict == "KILLED-behaviour"


def tally(verdicts):
    counts = {"KILLED-behaviour": 0, "CRASH": 0, "TIMEOUT": 0, "SURVIVED": 0}
    for verdict in verdicts:
        counts[verdict] += 1
    return counts


def classify(proc_rc, stdout, timed_out, name):
    if timed_out:
        return "TIMEOUT"
    if proc_rc == LOAD_FAILED:
        return "CRASH"
    if not isinstance(stdout, str):
        return "CRASH"
    lines = stdout.strip().splitlines()
    if ("LOAD-MARKER %s" % name) not in lines:
        return "CRASH"
    try:
        data = json.loads(lines[-1])
    except (ValueError, IndexError):
        return "CRASH"
    if not isinstance(data, dict):
        return "CRASH"
    failures, errors = data.get("failures", 0), data.get("errors", 0)
    if not isinstance(failures, int) or not isinstance(errors, int):
        return "CRASH"
    if failures > 0:
        return "KILLED-behaviour"
    if errors > 0:
        return "CRASH"
    return "SURVIVED"


def run_source(source, target, name, timeout=None):
    """Run one in-memory source for `target` through the child test runner."""
    if timeout is None:
        timeout = TIMEOUT["seconds"]
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-c", RUNNER, target, os.path.join(HERE, target + ".py"), name],
            input=source, capture_output=True, text=True, cwd=HERE, timeout=timeout,
        )
        return proc.returncode, proc.stdout, False
    except subprocess.TimeoutExpired:
        return None, "", True


def main():
    sources = {}
    for target in ("decision_gate", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["decision_gate"], "decision_gate", "baseline", TIMEOUT["seconds"])
    if classify(rc, stdout, timed_out, "baseline") != "SURVIVED":
        sys.stderr.write("DENY baseline: unmutated suite does not pass (on_expiry=%s)\n" % TIMEOUT["on_expiry"])
        return 2
    print("%-17s %-29s %-8s %s" % ("SURVIVED", "control", "unmutated", "load-marker:yes"))
    verdicts = []
    for name, target, old, new in MUTANTS:
        if sources[target].count(old) != 1:
            sys.stderr.write("DENY fragment: mutant %s fragment is not unique in %s.py\n" % (name, target))
            return 2
        rc, stdout, timed_out = run_source(sources[target].replace(old, new), target, name, TIMEOUT["seconds"])
        verdict = classify(rc, stdout, timed_out, name)
        verdicts.append(verdict)
        marker = "load-marker:yes" if ("LOAD-MARKER %s" % name) in stdout.splitlines() else "load-marker:no"
        if timed_out:
            detail = "timeout %ds, on_expiry %s" % (TIMEOUT["seconds"], TIMEOUT["on_expiry"])
        else:
            detail = stdout.strip().splitlines()[-1] if stdout.strip() else "rc %s" % rc
        tag = "required" if name in REQUIRED else "extra"
        print("%-17s %-29s %-8s %s %s" % (verdict, name, tag, marker, detail))
    counts = tally(verdicts)
    print("killed-behaviour %d / crash %d / timeout %d / survived %d (of %d; required %d)" % (
        counts["KILLED-behaviour"], counts["CRASH"], counts["TIMEOUT"], counts["SURVIVED"],
        len(MUTANTS), len(REQUIRED)))
    return 0 if counts["KILLED-behaviour"] == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
