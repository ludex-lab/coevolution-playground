"""Targeted mutants, applied in memory only; no file on disk is edited.

Each mutant replaces one fragment of finality_gate.py or of this runner, then a
fresh child `python3 -B` loads the mutated module under its real name and runs
test_finality_gate. The child prints `PROBE_LOADED <mutant>` only after it has
confirmed that the module the tests import is the mutated one.

Verdicts: KILLED (probe seen and a test assertion failed), SURVIVED (probe seen,
all tests pass), CRASH (load failure or test errors only), TIMEOUT (on_expiry
DENY), RUNNER_ERROR (probe line missing). Only KILLED is a kill; a crash, a
timeout or a missing probe never is. The unmutated control runs first and must
survive; otherwise the runner exits 2. Exit 0 only when every mutant is KILLED.
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
LOAD_FAILED = 97
GATE = "finality_gate"
RUN = "mutants"

REQUIRED = ("a_checks_retirement", "b_stop_is_final", "b_one_completion_is_final",
            "callback_ignored", "copyback_ignored", "unknown_guarantee_is_true",
            "escalate_as_pass", "new_owner_ops_counted", "barrier_ignored",
            "string_bool_accepted", "expiry_not_deny", "table_compare_counts_only",
            "timeout_counts_as_kill", "crash_counts_as_kill", "probe_unchecked")

MUTANTS = [
    ("a_checks_retirement", GATE,
     "    \"\"\"Signal only: a stop request or one completion before the handoff passes.\"\"\"\n",
     "    \"\"\"Signal only: a stop request or one completion before the handoff passes.\"\"\"\n"
     "    return arm_b(events, provider)[:2]\n"),
    ("b_stop_is_final", GATE,
     "            marks.append(guarantee(provider, \"stop_retires_queued\"))\n",
     "            marks.append(True)\n"),
    ("b_one_completion_is_final", GATE,
     "    if unretired:\n",
     "    if unretired and not any(kind == \"complete\" for kind, _arg in window):\n"),
    ("callback_ignored", GATE,
     "    if \"callback_queued\" in idx:\n",
     "    if False:\n"),
    ("copyback_ignored", GATE,
     "    if \"copyback_deferred\" in idx:\n",
     "    if False:\n"),
    ("unknown_guarantee_is_true", GATE,
     "    return provider.get(key)\n",
     "    return provider.get(key, True)\n"),
    ("escalate_as_pass", GATE,
     "        return (\"ESCALATE\", \"guarantee_unknown\", \",\".join(unknown))\n",
     "        return (\"PASS\", \"retired\", \"-\")\n"),
    ("new_owner_ops_counted", GATE,
     "    owned = [arg for kind, arg in window if kind == \"submit\"]\n",
     "    owned = [arg for kind, arg in events if kind == \"submit\"]\n"),
    ("barrier_ignored", GATE,
     "            marks.append(guarantee(provider, \"barrier_retires_all\"))\n",
     "            pass\n"),
    ("string_bool_accepted", GATE,
     "            if type(value) is not bool:\n",
     "            if value not in (True, False, \"true\", \"false\"):\n"),
    ("expiry_not_deny", GATE,
     "ON_EXPIRY_ACCEPTED = (\"DENY\",)\n",
     "ON_EXPIRY_ACCEPTED = (\"DENY\", \"PASS\")\n"),
    ("table_compare_counts_only", GATE,
     "    if observed != declared:\n",
     "    if len(observed) != len(declared):\n"),
    ("timeout_counts_as_kill", RUN,
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED\"\n"),
    ("crash_counts_as_kill", RUN,
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED\"\n"),
    ("probe_unchecked", RUN,
     "    if (\"PROBE_LOADED %s\" % name) not in lines:\n        return \"RUNNER_ERROR\"\n",
     "    if False:\n        return \"RUNNER_ERROR\"\n"),
]

CHILD = r"""
import io, json, sys, types, unittest
target, path, name = sys.argv[1], sys.argv[2], sys.argv[3]
src = sys.stdin.read()
try:
    mod = types.ModuleType(target)
    mod.__file__ = path
    sys.modules[target] = mod
    exec(compile(src, target + "_mutant", "exec"), mod.__dict__)
    import test_finality_gate
except Exception:
    sys.exit(97)
seen = test_finality_gate.G if target == "finality_gate" else getattr(test_finality_gate, target, None)
if seen is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_finality_gate))
print(json.dumps({"failures": len(res.failures), "errors": len(res.errors)}))
"""


def classify(proc_rc, stdout, timed_out, name):
    if timed_out:
        return "TIMEOUT"
    if proc_rc == LOAD_FAILED:
        return "CRASH"
    lines = stdout.strip().splitlines() if isinstance(stdout, str) else []
    if ("PROBE_LOADED %s" % name) not in lines:
        return "RUNNER_ERROR"
    try:
        data = json.loads(lines[-1])
    except (ValueError, IndexError):
        return "CRASH"
    if not isinstance(data, dict):
        return "CRASH"
    failures, errors = data.get("failures"), data.get("errors")
    if type(failures) is not int or type(errors) is not int:
        return "CRASH"
    if failures > 0:
        return "KILLED"
    if errors > 0:
        return "CRASH"
    return "SURVIVED"


def run_source(source, target, name):
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-c", CHILD, target, os.path.join(HERE, target + ".py"), name],
            input=source, capture_output=True, text=True, cwd=HERE, timeout=TIMEOUT["seconds"])
        return proc.returncode, proc.stdout, False
    except subprocess.TimeoutExpired:
        return None, "", True


def main():
    if TIMEOUT["on_expiry"] != "DENY":
        sys.stderr.write("DENY bad_timeout: runner on_expiry must be DENY\n")
        return 2
    sources = {}
    for target in (GATE, RUN):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources[GATE], GATE, "control")
    control = classify(rc, stdout, timed_out, "control")
    if control != "SURVIVED":
        sys.stderr.write("DENY control: the unmutated suite did not survive (%s)\n" % control)
        return 2
    print("%-13s %-27s %-9s %-9s %s" % ("verdict", "mutant", "role", "probe", "tests"))
    print("%-13s %-27s %-9s %-9s %s" % ("SURVIVED", "control", "unmutated", "yes", stdout.strip().splitlines()[-1]))
    counts = {"KILLED": 0, "SURVIVED": 0, "CRASH": 0, "TIMEOUT": 0, "RUNNER_ERROR": 0}
    for name, target, old, new in MUTANTS:
        if sources[target].count(old) != 1:
            sys.stderr.write("DENY fragment: mutant %s fragment is not unique in %s.py\n" % (name, target))
            return 2
        rc, stdout, timed_out = run_source(sources[target].replace(old, new), target, name)
        verdict = classify(rc, stdout, timed_out, name)
        counts[verdict] += 1
        lines = stdout.strip().splitlines() if isinstance(stdout, str) else []
        probe = "yes" if ("PROBE_LOADED %s" % name) in lines else "no"
        print("%-13s %-27s %-9s %-9s %s" % (verdict, name, "required" if name in REQUIRED else "extra",
                                             probe, lines[-1] if lines else ""))
    print("killed %d / survived %d / crash %d / timeout %d / runner_error %d (of %d; required %d; control survived)"
          % (counts["KILLED"], counts["SURVIVED"], counts["CRASH"], counts["TIMEOUT"],
             counts["RUNNER_ERROR"], len(MUTANTS), len(REQUIRED)))
    return 0 if counts["KILLED"] == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
