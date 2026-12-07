"""Targeted mutants of reconcile.py (and of this runner), applied in memory only; no file on disk is edited.

Each mutated source replaces one module inside a fresh child `python3 -B` that runs test_reconcile. After the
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

REQUIRED = ("drop_crosslist_subtraction", "always_count_notes", "null_as_zero", "hold_to_reconciled",
            "accept_any_on_expiry", "timeout_counts_as_kill", "crash_counts_as_kill",
            "missing_probe_is_kill", "missing_probe_is_crash")

G = "reconcile"
MUTANTS = [
    ("drop_crosslist_subtraction", G,
     "    cross = sum(r[\"count\"] for r in issue[\"rows\"]\n                if any(p in r[\"record\"] for p in declared[\"crosslist_phrases\"]))\n",
     "    cross = 0\n"),
    ("cross_subtracts_one", G,
     "    cross = sum(r[\"count\"] for r in issue[\"rows\"]",
     "    cross = sum(1 for r in issue[\"rows\"]"),
    ("always_count_notes", G,
     "    expected = stories + (notes if declared[\"notes_counted\"] is True else 0)\n",
     "    expected = stories + notes\n"),
    ("never_count_notes", G,
     "    expected = stories + (notes if declared[\"notes_counted\"] is True else 0)\n",
     "    expected = stories\n"),
    ("null_as_zero", G,
     "    if not issue[\"rows\"] or any(c is None for c in counts):\n",
     "    counts = [c or 0 for c in counts]\n    if not issue[\"rows\"]:\n"),
    ("hold_to_reconciled", G,
     "        verdict, code = HOLD, 1\n",
     "        verdict, code = RECONCILED, 0\n"),
    ("hold_exit_zero", G,
     "        verdict, code = HOLD, 1\n",
     "        verdict, code = HOLD, 0\n"),
    ("escalate_exit_zero", G,
     "        verdict, code = ESCALATE, 1\n",
     "        verdict, code = ESCALATE, 0\n"),
    ("safe_fallback_exit_one", G,
     "\"difference\": None, \"verdict\": SAFE_FALLBACK, \"exit\": 0}",
     "\"difference\": None, \"verdict\": SAFE_FALLBACK, \"exit\": 1}"),
    ("accept_any_on_expiry", G,
     "    if doc[\"TIMEOUT\"] != TIMEOUT or type(doc[\"TIMEOUT\"].get(\"seconds\")) is not int:\n",
     "    if False:\n"),
    ("on_unmeasured_unchecked", G,
     "    if doc[\"on_unmeasured\"] != ON_UNMEASURED:\n",
     "    if False:\n"),
    ("fold_typographic_apostrophe", G,
     "    text = html.unescape(heading).strip()\n",
     "    text = html.unescape(heading).replace(\"\\u2019\", \"'\").strip()\n"),
    ("no_entity_decode", G,
     "    text = html.unescape(heading).strip()\n",
     "    text = heading.strip()\n"),
    ("loose_note_prefix", G,
     "        if text.startswith(prefix):\n",
     "        if prefix in text:\n"),
    ("hold_minus_only", G,
     "abs(difference) == notes",
     "difference == -notes"),
    ("hold_when_declared", G,
     "declared[\"notes_counted\"] == UNDECLARED and notes > 0 and ",
     "notes > 0 and "),
    ("negative_count_accepted", G,
     "            if count < 0:\n",
     "            if False:\n"),
    ("bool_count_accepted", G,
     "            if type(count) is not int:\n",
     "            if not isinstance(count, int):\n"),
    ("duplicate_area_accepted", G,
     "        if area in areas:\n",
     "        if False:\n"),
    ("cr_accepted", G,
     "    if b\"\\r\" in raw:\n",
     "    if False:\n"),
    ("deny_exit_one", G,
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 2\n",
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 1\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED\"\n"),
    ("missing_probe_is_kill", "mutants",
     "    if (\"PROBE_LOADED %s\" % name) not in lines:\n        return \"RUNNER_ERROR\"\n",
     "    if (\"PROBE_LOADED %s\" % name) not in lines:\n        return \"KILLED\"\n"),
    ("missing_probe_is_crash", "mutants",
     "    if (\"PROBE_LOADED %s\" % name) not in lines:\n        return \"RUNNER_ERROR\"\n",
     "    if (\"PROBE_LOADED %s\" % name) not in lines:\n        return \"CRASH\"\n"),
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
    import test_reconcile
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_reconcile, "G" if target == "reconcile" else target, None) is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_reconcile))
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
    for target in ("reconcile", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["reconcile"], "reconcile", "control", TIMEOUT["seconds"])
    control = classify(rc, stdout, timed_out, "control")
    if control != "SURVIVED":
        sys.stderr.write("DENY control: the unmutated suite does not pass (%s)\n" % control)
        return 2
    print("%-13s %-30s %-9s %s" % ("SURVIVED", "control", "unmutated", "PROBE_LOADED control"))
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
        print("%-13s %-30s %-9s %s %s" % (
            verdict, name, "required" if name in REQUIRED else "extra", probe, detail))
    counts = tally(verdicts)
    print("killed %d / crash %d / timeout %d / runner_error %d / survived %d (of %d; required %d; control survived)" % (
        counts["KILLED"], counts["CRASH"], counts["TIMEOUT"], counts["RUNNER_ERROR"], counts["SURVIVED"],
        len(verdicts), len(REQUIRED)))
    return 0 if all(is_killed(v) for v in verdicts) else 1


if __name__ == "__main__":
    sys.exit(main())
