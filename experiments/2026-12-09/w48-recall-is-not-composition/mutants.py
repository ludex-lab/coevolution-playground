"""Targeted mutants of check.py (and of this runner), applied in memory only; no file on disk is edited.

Each mutated source replaces one module inside a fresh child `python3 -B` that runs test_check. After the
mutated module has loaded and is confirmed to be the one the tests import, the child prints `PROBE_LOADED <name>`.
Verdicts, counted separately:
  KILLED        a test assertion failed
  SURVIVED      every test passed
  CRASH         the mutated source did not load, or only test errors (no assertion failure)
  TIMEOUT       ran past TIMEOUT.seconds; on_expiry DENY
  RUNNER_ERROR  the probe line is missing or the result line is unreadable
Only KILLED is a kill. The unmutated control runs first and must be SURVIVED, otherwise the runner exits 2.
Exit 0 only when every mutant is KILLED.
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = {"seconds": 60, "on_expiry": "DENY"}
LOAD_FAILED = 97

REQUIRED = ("tolerance_off_by_one", "unit_check_skipped", "bridge_wrong_card", "arm_a_for_arm_b",
            "operator_from_reader", "sum_over_uncited_cards", "timeout_counts_as_kill", "crash_counts_as_kill",
            "missing_probe_is_kill", "mismatch_exit_forced_zero", "keys_from_reader", "recall_check_skipped")

MUTANTS = [
    ("tolerance_off_by_one", "check",
     "    if abs(diff) <= task[\"tolerance\"]:\n",
     "    if abs(diff) < task[\"tolerance\"]:\n"),
    ("tolerance_plus_one", "check",
     "    if abs(diff) <= task[\"tolerance\"]:\n",
     "    if abs(diff) <= task[\"tolerance\"] + 1:\n"),
    ("unit_check_skipped", "check",
     "    if not ok:\n        return \"HOLD unit_mismatch\", detail\n",
     "    if False:\n        return \"HOLD unit_mismatch\", detail\n"),
    ("product_factor_counted_as_unit", "check",
     "        dims = [c[\"unit\"] for c in cards if c[\"unit\"] != FACTOR]\n",
     "        dims = [c[\"unit\"] for c in cards]\n"),
    ("bridge_wrong_card", "check",
     "    cur = cited[task[\"keys\"][0]]\n    while cur[\"unit\"] == LINK:\n        cur = cited[cur[\"value\"]]\n",
     "    cur = [cited[k] for k in out[\"cited_keys\"] if cited[k][\"unit\"] != LINK][-1]\n"),
    ("bridge_chain_unchecked", "check",
     "            if card[\"unit\"] != LINK or card[\"value\"] != nxt:\n",
     "            if card[\"unit\"] != LINK:\n"),
    ("arm_a_for_arm_b", "check",
     "ARMS = {\"A\": arm_a, \"B\": arm_b}\n",
     "ARMS = {\"A\": arm_a, \"B\": arm_a}\n"),
    ("recall_check_skipped", "check",
     "    if verdict[0] != \"OK\":\n        return verdict\n    cited",
     "    if False:\n        return verdict\n    cited"),
    ("operator_from_reader", "check",
     "    op = task[\"operator\"]\n    if op == \"sum\":\n",
     "    op = out.get(\"operator\", task[\"operator\"])\n    if op == \"sum\":\n"),
    ("keys_from_reader", "check",
     "    missing = [k for k in task[\"keys\"] if k not in out[\"cited_keys\"]]\n",
     "    missing = [k for k in out.get(\"required_keys\", task[\"keys\"]) if k not in out[\"cited_keys\"]]\n"),
    ("smuggle_check_removed", "check",
     "            if key in SMUGGLED:\n",
     "            if False:\n"),
    ("sum_over_uncited_cards", "check",
     "        for c in cards:\n            total += c[\"value\"]\n",
     "        for c in [x for x in deck.values() if x[\"unit\"] == task[\"unit\"]]:\n            total += c[\"value\"]\n"),
    ("product_as_sum", "check",
     "            total *= c[\"value\"]\n",
     "            total += c[\"value\"]\n"),
    ("diff_sign_flipped", "check",
     "    diff = out[\"answer\"] - expected\n",
     "    diff = expected - out[\"answer\"]\n"),
    ("mismatch_exit_forced_zero", "check",
     "        lines.append(\"result=MISMATCH\")\n        return lines, 1\n",
     "        lines.append(\"result=MISMATCH\")\n        return lines, 0\n"),
    ("flagged_exit_forced_zero", "check",
     "        return lines, 0 if counts[0] == len(rows) else 1\n",
     "        return lines, 0\n"),
    ("deny_exit_one", "check",
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 2\n",
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 1\n"),
    ("duplicate_key_accepted", "check",
     "        if key in out:\n            raise Deny(\"bad_json\"",
     "        if False:\n            raise Deny(\"bad_json\""),
    ("bool_answer_accepted", "check",
     "    if type(value) not in (int, Decimal):\n",
     "    if not isinstance(value, (int, Decimal)):\n"),
    ("unknown_key_accepted", "check",
     "        if key not in names:\n            raise Deny(\"unknown_key\"",
     "        if False:\n            raise Deny(\"unknown_key\""),
    ("timeout_ignored", "check",
     "        if deadline is not None and time.monotonic() > deadline:\n",
     "        if False:\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED\"\n"),
    ("missing_probe_is_kill", "mutants",
     "    if (\"PROBE_LOADED %s\" % name) not in lines:\n        return \"RUNNER_ERROR\"\n",
     "    if (\"PROBE_LOADED %s\" % name) not in lines:\n        return \"KILLED\"\n"),
]

TARGETS = ("check", "mutants")
ALIAS = {"check": "C", "mutants": "mutants"}

RUNNER = r"""
import io, json, sys, types, unittest
target, path, name, alias = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
src = sys.stdin.read()
try:
    mod = types.ModuleType(target)
    mod.__file__ = path
    sys.modules[target] = mod
    exec(compile(src, target + "_mutant", "exec"), mod.__dict__)
    import test_check
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_check, alias, None) is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_check))
print(json.dumps({"failures": len(res.failures), "errors": len(res.errors),
                  "failed": sorted(t.id().split(".", 1)[1] for t, _ in res.failures),
                  "errored": sorted(t.id().split(".", 1)[1] for t, _ in res.errors)}))
"""


def is_killed(verdict):
    return verdict == "KILLED"


def tally(verdicts):
    counts = {"KILLED": 0, "CRASH": 0, "TIMEOUT": 0, "SURVIVED": 0, "RUNNER_ERROR": 0}
    for verdict in verdicts:
        counts[verdict] += 1
    return counts


def classify(proc_rc, stdout, timed_out, name):
    if timed_out:
        return "TIMEOUT"
    if proc_rc == LOAD_FAILED:
        return "CRASH"
    if not isinstance(stdout, str):
        return "RUNNER_ERROR"
    lines = stdout.strip().splitlines()
    if ("PROBE_LOADED %s" % name) not in lines:
        return "RUNNER_ERROR"
    try:
        data = json.loads(lines[-1])
    except (ValueError, IndexError):
        return "RUNNER_ERROR"
    if not isinstance(data, dict):
        return "RUNNER_ERROR"
    failures, errors = data.get("failures", 0), data.get("errors", 0)
    if type(failures) is not int or type(errors) is not int:
        return "RUNNER_ERROR"
    if failures > 0:
        return "KILLED"
    if errors > 0:
        return "CRASH"
    return "SURVIVED"


def run_source(source, target, name, timeout):
    """Run one in-memory source for `target` through the child test runner."""
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-c", RUNNER, target, os.path.join(HERE, target + ".py"), name, ALIAS[target]],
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
    for target in TARGETS:
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["check"], "check", "control", TIMEOUT["seconds"])
    control = classify(rc, stdout, timed_out, "control")
    if control != "SURVIVED":
        sys.stderr.write("DENY control: the unmutated suite does not pass (%s)\n" % control)
        return 2
    print("%-13s %-36s %-9s %s" % ("SURVIVED", "control", "unmutated", "PROBE_LOADED control"))
    verdicts = []
    for name, target, old, new in MUTANTS:
        if sources[target].count(old) != 1:
            sys.stderr.write("DENY fragment: mutant %s fragment is not unique in %s.py\n" % (name, target))
            return 2
        rc, stdout, timed_out = run_source(sources[target].replace(old, new), target, name, TIMEOUT["seconds"])
        verdict = classify(rc, stdout, timed_out, name)
        verdicts.append(verdict)
        lines = stdout.strip().splitlines() if isinstance(stdout, str) else []
        probe = "PROBE_LOADED" if ("PROBE_LOADED %s" % name) in lines else "no-probe"
        detail = lines[-1] if lines and verdict not in ("TIMEOUT", "RUNNER_ERROR") else ""
        print("%-13s %-36s %-9s %s %s" % (
            verdict, name, "required" if name in REQUIRED else "extra", probe, detail))
    counts = tally(verdicts)
    print("killed %d / crash %d / timeout %d / runner_error %d / survived %d (of %d; required %d; control survived)" % (
        counts["KILLED"], counts["CRASH"], counts["TIMEOUT"], counts["RUNNER_ERROR"], counts["SURVIVED"],
        len(verdicts), len(REQUIRED)))
    return 0 if all(is_killed(v) for v in verdicts) else 1


if __name__ == "__main__":
    sys.exit(main())
