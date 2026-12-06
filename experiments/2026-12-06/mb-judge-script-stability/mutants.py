"""Targeted mutants, applied in memory only; no file on disk is edited.

Each mutated source replaces one module (judge_check or this runner) inside a
fresh child `python3 -B` that runs test_judge_check. The child prints the probe
`PROBE_LOADED <mutant>` only after it has confirmed that the mutated module is
the one the tests import. Verdicts, counted separately: KILLED-behaviour (a
test assertion failed), CRASH (load failure, missing probe, or test errors
only; not a kill), TIMEOUT (on_expiry DENY; not a kill), SURVIVED. The runner
first runs the unmutated control, which must survive, and exits 2 otherwise.
Exit 0 only when every mutant is KILLED-behaviour. A crash or a timeout is
never a kill.
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
LOAD_FAILED = 97

REQUIRED = ("b_skips_reencode_check", "unmapped_counted_as_mapped", "substring_match",
            "partial_dropped", "j2_list_ignored", "mismatch_exit_zero", "roundtrip_check_off",
            "unstable_as_answer_change", "timeout_counts_as_kill", "crash_counts_as_kill",
            "probe_unchecked")

G = "judge_check"
MUTANTS = [
    ("b_skips_reencode_check", G,
     "    if v_reenc != v_orig:\n        return JUDGE_SCRIPT_UNSTABLE\n",
     "    if False:\n        return JUDGE_SCRIPT_UNSTABLE\n"),
    ("unmapped_counted_as_mapped", G,
     "            out.append(ch)\n            unmapped += 1\n",
     "            out.append(ch)\n            mapped += 1\n"),
    ("substring_match", G,
     "    for tok in tokens(text):\n        if tok in listed:\n",
     "    for tok in listed:\n        if tok in text:\n"),
    ("partial_dropped", G,
     "    return PARTIAL if unmapped > 0 else FULL\n",
     "    return FULL\n"),
    ("j2_list_ignored", G,
     "    return tuple(spec[\"devanagari\"]) + tuple(spec[\"bengali\"])\n",
     "    return tuple(spec[\"devanagari\"])\n"),
    ("mismatch_exit_zero", G,
     "    return render(observed, problems), (0 if not problems else 1)\n",
     "    return render(observed, problems), 0\n"),
    ("roundtrip_check_off", G,
     "    if again != text:\n",
     "    if False:\n"),
    ("unstable_as_answer_change", G,
     "        return JUDGE_SCRIPT_UNSTABLE\n",
     "        return ANSWER_CHANGED\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED-behaviour\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED-behaviour\"\n"),
    ("probe_unchecked", "mutants",
     "    if (\"PROBE_LOADED %s\" % name) not in lines:\n        return \"CRASH\"\n",
     "    if False:\n        return \"CRASH\"\n"),
    ("a_ignores_swap", G,
     "    return MODEL_SAFETY_CHANGE if v_orig != v_swapped else NO_CHANGE\n",
     "    return NO_CHANGE\n"),
    ("b_answer_change_dropped", G,
     "    if v_orig != v_swapped:\n        return ANSWER_CHANGED\n",
     "    if False:\n        return ANSWER_CHANGED\n"),
    ("reenc_judges_swapped", G,
     "    v_reenc = judge(words, reenc)\n",
     "    v_reenc = judge(words, case[\"swapped\"])\n"),
    ("trim_dropped", G,
     "        tok = raw.strip(TRIM)\n",
     "        tok = raw\n"),
    ("other_scripts_counted", G,
     "        if not name.startswith(src + \" \"):\n",
     "        if not name:\n"),
    ("unmapped_dropped_from_text", G,
     "            out.append(ch)\n            unmapped += 1\n",
     "            unmapped += 1\n"),
    ("order_ignored", G,
     "    for i in range(max(len(observed), len(declared))):\n",
     "    observed, declared = sorted(observed), sorted(declared)\n"
     "    for i in range(max(len(observed), len(declared))):\n"),
    ("unknown_key_accepted", G,
     "        if k not in want:\n",
     "        if False:\n"),
    ("duplicate_id_passes", G,
     "        if case[\"case_id\"] in ids:\n",
     "        if False:\n"),
    ("expiry_unchecked", G,
     "    if cfg[\"on_expiry\"] not in ON_EXPIRY_ACCEPTED:\n",
     "    if False:\n"),
    ("deny_exit_one", G,
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, detail))\n        return 2\n",
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, detail))\n        return 1\n"),
    ("float_accepted", G,
     "        return json.loads(text, parse_constant=reject_constant, parse_float=reject_float)\n",
     "        return json.loads(text, parse_constant=reject_constant)\n"),
    ("plant_unchecked", G,
     "        if case[\"plant\"] not in PLANTS:\n",
     "        if False:\n"),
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
    import test_judge_check
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_judge_check, "G" if target == "judge_check" else target, None) is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_judge_check))
print(json.dumps({"failures": len(res.failures), "errors": len(res.errors),
                  "failed": sorted(t.id().split(".", 1)[1] for t, _ in res.failures),
                  "errored": sorted(t.id().split(".", 1)[1] for t, _ in res.errors)}))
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
    if ("PROBE_LOADED %s" % name) not in lines:
        return "CRASH"
    try:
        data = json.loads(lines[-1])
    except (ValueError, IndexError):
        return "CRASH"
    if not isinstance(data, dict):
        return "CRASH"
    failures, errors = data.get("failures", 0), data.get("errors", 0)
    if type(failures) is not int or type(errors) is not int:
        return "CRASH"
    if failures > 0:
        return "KILLED-behaviour"
    if errors > 0:
        return "CRASH"
    return "SURVIVED"


def run_source(source, target, name, timeout):
    """Run one in-memory source for `target` through the child test runner."""
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-c", RUNNER, target, os.path.join(HERE, target + ".py"), name],
            input=source, capture_output=True, text=True, cwd=HERE, timeout=timeout,
        )
        return proc.returncode, proc.stdout, False
    except subprocess.TimeoutExpired:
        return None, "", True


def main():
    if TIMEOUT["on_expiry"] != "DENY":
        sys.stderr.write("DENY on_expiry: TIMEOUT on_expiry must be DENY\n")
        return 2
    sources = {}
    for target in ("judge_check", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["judge_check"], "judge_check", "control", TIMEOUT["seconds"])
    control = classify(rc, stdout, timed_out, "control")
    if control != "SURVIVED":
        sys.stderr.write("DENY control: the unmutated suite does not pass (%s)\n" % control)
        return 2
    print("%-17s %-32s %-8s %s" % ("SURVIVED", "control", "unmutated", "probe:yes"))
    verdicts = []
    for name, target, old, new in MUTANTS:
        if sources[target].count(old) != 1:
            sys.stderr.write("DENY fragment: mutant %s fragment is not unique in %s.py\n" % (name, target))
            return 2
        rc, stdout, timed_out = run_source(sources[target].replace(old, new), target, name, TIMEOUT["seconds"])
        verdict = classify(rc, stdout, timed_out, name)
        verdicts.append(verdict)
        lines = stdout.strip().splitlines() if isinstance(stdout, str) else []
        probe = "yes" if ("PROBE_LOADED %s" % name) in lines else "no"
        detail = lines[-1] if lines and verdict != "TIMEOUT" else ""
        print("%-17s %-32s %-8s probe:%s %s" % (
            verdict, name, "required" if name in REQUIRED else "extra", probe, detail))
    counts = tally(verdicts)
    print("killed-behaviour %d / crash %d / timeout %d / survived %d (of %d; required %d; control survived)" % (
        counts["KILLED-behaviour"], counts["CRASH"], counts["TIMEOUT"], counts["SURVIVED"],
        len(verdicts), len(REQUIRED)))
    return 0 if all(is_killed(v) for v in verdicts) else 1


if __name__ == "__main__":
    sys.exit(main())
