"""Targeted mutants, applied in memory only; no file on disk is edited.

Each mutated source replaces one module (grade_gate or this runner) inside a
fresh child `python3 -B` that runs test_grade_gate. The child prints the probe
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

REQUIRED = ("higher_score_counts_as_pass_in_b", "one_side_only_in_b", "base_check_dropped",
            "base_read_decimal", "threshold_flip", "tie_flip", "type_check_dropped",
            "expiry_not_deny", "bool_as_number", "nan_accepted", "str_subclass_accepted",
            "key_type_unchecked", "table_compare_counts_only", "order_ignored",
            "gate_exit_on_mismatch", "deny_exit_one", "pin_check_off", "flip_check_off",
            "timeout_counts_as_kill", "crash_counts_as_kill", "probe_unchecked")

G = "grade_gate"
MUTANTS = [
    ("higher_score_counts_as_pass_in_b", G,
     "    ok_valid, ok_invalid = side_correct(pair, v), side_correct(pair, 1 - v)\n",
     "    if pair[\"wordings\"][v][\"score\"] > pair[\"wordings\"][1 - v][\"score\"]:\n"
     "        return PASS, \"both_correct\"\n"
     "    ok_valid, ok_invalid = side_correct(pair, v), side_correct(pair, 1 - v)\n"),
    ("one_side_only_in_b", G,
     "    if ok_valid and ok_invalid:\n",
     "    if ok_valid or ok_invalid:\n"),
    ("base_check_dropped", G,
     "    want = read_reference(item[\"reference\"])\n"
     "    got = read_in_base(item[\"candidate\"], item[\"base\"])\n"
     "    same = want is not None and got == want\n",
     "    same = naive_decimal(item[\"reference\"]) == naive_decimal(item[\"candidate\"])\n"),
    ("base_read_decimal", G,
     "    if base == 16 and text[:2] in (\"0x\", \"0X\"):\n"
     "        return digits_value(text[2:], 16)\n    return digits_value(text, base)\n",
     "    return digits_value(text, 10)\n"),
    ("threshold_flip", G,
     "    if score > threshold:\n",
     "    if score < threshold:\n"),
    ("tie_flip", G,
     "TIE_ACCEPTS = False\n",
     "TIE_ACCEPTS = True\n"),
    ("type_check_dropped", G,
     "    if type(value) is not int and type(value) is not float:\n",
     "    if not isinstance(value, (int, float)):\n"),
    ("expiry_not_deny", G,
     "    if cfg[\"on_expiry\"] not in ON_EXPIRY_ACCEPTED:\n",
     "    if False:\n"),
    ("bool_as_number", G,
     "    if type(value) is not int:\n",
     "    if not isinstance(value, int):\n"),
    ("nan_accepted", G,
     "    if not math.isfinite(value):\n",
     "    if False:\n"),
    ("str_subclass_accepted", G,
     "    if type(value) is not str:\n",
     "    if not isinstance(value, str):\n"),
    ("key_type_unchecked", G,
     "        if type(k) is not str:\n",
     "        if False:\n"),
    ("table_compare_counts_only", G,
     "    \"\"\"Row-by-row compare, in order; a swap with equal counts still differs.\"\"\"\n",
     "    if sorted(r[1:] for r in observed) == sorted(r[1:] for r in declared):\n        return []\n"),
    ("order_ignored", G,
     "    for i in range(max(len(observed), len(declared))):\n",
     "    observed, declared = sorted(observed), sorted(declared)\n"
     "    for i in range(max(len(observed), len(declared))):\n"),
    ("gate_exit_on_mismatch", G,
     "    return render(observed, problems), (0 if not problems else 1)\n",
     "    return render(observed, problems), 0\n"),
    ("deny_exit_one", G,
     "        sys.stderr.write(\"DENY %s: %s\\n\" % (exc.code, detail))\n        return 2\n",
     "        sys.stderr.write(\"DENY %s: %s\\n\" % (exc.code, detail))\n        return 1\n"),
    ("pin_check_off", G,
     "        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:\n",
     "        if len(data) != size:\n"),
    ("flip_check_off", G,
     "    if gold_valid(pair, 0) == gold_valid(pair, 1):\n",
     "    if False:\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED-behaviour\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED-behaviour\"\n"),
    ("probe_unchecked", "mutants",
     "    if (\"PROBE_LOADED %s\" % name) not in lines:\n        return \"CRASH\"\n",
     "    if False:\n        return \"CRASH\"\n"),
    ("a_requires_both", G,
     "        return PASS, \"valid_side_higher\"\n",
     "        return arm_b_pair(pair)\n"),
    ("a_one_side_dropped", G,
     "    if side_correct(pair, 0) or side_correct(pair, 1):\n",
     "    if False:\n"),
    ("naive_reads_hex", G,
     "    if int(lead) == 0:\n        return (0, \"\")\n",
     "    if int(lead) == 0:\n"
     "        return (int(rest[1:] or \"0\", 16) if rest[:1] in (\"x\", \"X\") else 0, \"\")\n"),
    ("reference_notation_ignored", G,
     "    if text[:2] in (\"0x\", \"0X\"):\n        return digits_value(text[2:], 16)\n"
     "    return digits_value(text, 10)\n",
     "    return digits_value(text, 10)\n"),
    ("residue_least_ignored", G,
     " and (0 <= c < m or not req[\"least\"])",
     ""),
    ("sign_positive_ignored", G,
     " and (c > 0 or not req[\"positive_only\"])",
     ""),
    ("hex_case_sensitive", G,
     "    for c in text.lower():\n",
     "    for c in text:\n"),
    ("size_cap_off", G,
     "        if len(data) > MAX_BYTES:\n",
     "        if len(data) > MAX_BYTES + 1:\n"),
    ("depth_cap_off", G,
     "        if depth > MAX_JSON_DEPTH:\n",
     "        if depth > MAX_JSON_DEPTH + 1:\n"),
    ("item_cap_off", G,
     "        if len(items) > MAX_ITEMS:\n",
     "        if len(items) > MAX_ITEMS + 1:\n"),
    ("duplicate_id_passes", G,
     "            if item[\"id\"] in ids:\n",
     "            if False:\n"),
    ("cr_accepted", G,
     "    if b\"\\r\" in data:\n",
     "    if False:\n"),
    ("threshold_unchecked", G,
     "    if world[\"threshold\"] != DEFAULT_THRESHOLD:\n",
     "    if False:\n"),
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
    import test_grade_gate
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_grade_gate, target, None) is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_grade_gate))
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
    for target in ("grade_gate", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["grade_gate"], "grade_gate", "control", TIMEOUT["seconds"])
    control = classify(rc, stdout, timed_out, "control")
    if control != "SURVIVED":
        sys.stderr.write("DENY control: the unmutated suite does not pass (%s)\n" % control)
        return 2
    print("%-17s %-33s %-8s %s" % ("SURVIVED", "control", "unmutated", "probe:yes"))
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
        print("%-17s %-33s %-8s probe:%s %s" % (
            verdict, name, "required" if name in REQUIRED else "extra", probe, detail))
    counts = tally(verdicts)
    print("killed-behaviour %d / crash %d / timeout %d / survived %d (of %d; required %d; control survived)" % (
        counts["KILLED-behaviour"], counts["CRASH"], counts["TIMEOUT"], counts["SURVIVED"],
        len(verdicts), len(REQUIRED)))
    return 0 if all(is_killed(v) for v in verdicts) else 1


if __name__ == "__main__":
    sys.exit(main())
