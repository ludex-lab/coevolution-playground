"""Targeted mutants of stopped.py (and of this runner), applied in memory only; no file on disk is edited.

Each mutated source replaces one module inside a fresh child `python3 -B` that runs test_stopped. After the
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

REQUIRED = ("completion_ignores_workspace_passes", "stopped_uses_last_step", "off_by_one_at_k",
            "tie_reported_as_flip", "flip_compares_scores", "readoff_ignores_real_stop",
            "frozen_check_skipped", "mismatch_exit_forced_zero")

G = "stopped"
MUTANTS = [
    ("completion_ignores_workspace_passes", G,
     "        if rec[\"step\"] <= k and rec[\"submitted\"] and rec[\"workspace_passes\"]:\n",
     "        if rec[\"step\"] <= k and rec[\"submitted\"]:\n"),
    ("completion_ignores_submitted", G,
     "        if rec[\"step\"] <= k and rec[\"submitted\"] and rec[\"workspace_passes\"]:\n",
     "        if rec[\"step\"] <= k and rec[\"workspace_passes\"]:\n"),
    ("stopped_uses_last_step", G,
     "    at = min(k, records[-1][\"step\"])\n",
     "    at = records[-1][\"step\"]\n"),
    ("off_by_one_at_k", G,
     "        if rec[\"step\"] <= k and",
     "        if rec[\"step\"] < k and"),
    ("stopped_off_by_one", G,
     "    at = min(k, records[-1][\"step\"])\n",
     "    at = max(1, min(k - 1, records[-1][\"step\"]))\n"),
    ("tie_reported_as_flip", G,
     "    if win_c == TIE or win_s == TIE:\n        return TIE\n",
     ""),
    ("tie_picks_first_agent", G,
     "    if len(top) > 1:\n        return TIE\n",
     ""),
    ("flip_compares_scores", G,
     "    return {\"k\": k, \"completion_only\": comp, \"stopped_state\": stop,\n            \"winner_c\": win_c, \"winner_s\": win_s, \"status\": flip_status(win_c, win_s)}\n",
     "    return {\"k\": k, \"completion_only\": comp, \"stopped_state\": stop,\n            \"winner_c\": win_c, \"winner_s\": win_s,\n            \"status\": TIE if TIE in (win_c, win_s) else (\"WINNER_FLIP\" if list(comp.values()) != list(stop.values()) else \"SAME\")}\n"),
    ("readoff_ignores_real_stop", G,
     "            want = stopped_state(real[agent][task], k)\n",
     "            want = got\n"),
    ("tolerance_ignored", G,
     "    elif len(flagged) > tolerance:\n",
     "    elif len(flagged) > 0:\n"),
    ("tolerance_off_by_one", G,
     "    elif len(flagged) > tolerance:\n",
     "    elif len(flagged) >= tolerance:\n"),
    ("frozen_check_skipped", G,
     "        if frozen is not None and rec[\"workspace_passes\"] != frozen:\n",
     "        if False:\n"),
    ("mismatch_exit_forced_zero", G,
     "        return lines, 1\n",
     "        return lines, 0\n"),
    ("status_not_compared", G,
     "for f in (\"completion_only\", \"stopped_state\", \"status\")",
     "for f in (\"completion_only\", \"stopped_state\")"),
    ("deny_exit_one", G,
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 2\n",
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 1\n"),
    ("unknown_key_accepted", G,
     "        if key not in required and key not in optional:\n",
     "        if False:\n"),
    ("bool_step_accepted", G,
     "        if type(rec[\"step\"]) is not int:\n",
     "        if not isinstance(rec[\"step\"], int):\n"),
    ("step_gap_accepted", G,
     "        if rec[\"step\"] != index + 1:\n",
     "        if False:\n"),
    ("real_past_k_accepted", G,
     "            if len(real[agent][task]) > k:\n",
     "            if False:\n"),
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

RUNNER = r"""
import io, json, sys, types, unittest
target, path, name = sys.argv[1], sys.argv[2], sys.argv[3]
src = sys.stdin.read()
try:
    mod = types.ModuleType(target)
    mod.__file__ = path
    sys.modules[target] = mod
    exec(compile(src, target + "_mutant", "exec"), mod.__dict__)
    import test_stopped
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_stopped, "G" if target == "stopped" else target, None) is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_stopped))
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
    for target in ("stopped", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["stopped"], "stopped", "control", TIMEOUT["seconds"])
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
