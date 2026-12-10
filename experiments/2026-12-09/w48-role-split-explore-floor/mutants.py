"""Targeted mutants of sim.py and monitor.py (and of this runner), applied in memory only; no file on disk is edited.

Each mutated source replaces one module inside a fresh child `python3 -B` that runs test_role_split. After the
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

REQUIRED = ("threshold_off_by_one", "window_off_by_one", "role_swap", "sharing_ignored",
            "decaying_epsilon", "collapse_uses_arm_a_floor", "collapse_w_off_by_one",
            "narrowing_labelled_alarm", "mismatch_exit_forced_zero",
            "timeout_counts_as_kill", "crash_counts_as_kill", "missing_probe_is_kill")

MUTANTS = [
    ("threshold_off_by_one", "monitor",
     "        if distinct_in_window(trace, role, i, window) < floor:\n",
     "        if distinct_in_window(trace, role, i, window) <= floor:\n"),
    ("floor_minus_one", "monitor",
     "        if distinct_in_window(trace, role, i, window) < floor:\n",
     "        if distinct_in_window(trace, role, i, window) < floor - 1:\n"),
    ("window_off_by_one", "monitor",
     "    return len({rec[\"visits\"][role] for rec in trace[i - window + 1:i + 1]})\n",
     "    return len({rec[\"visits\"][role] for rec in trace[i - window + 2:i + 1]})\n"),
    ("window_start_early", "monitor",
     "    for i in range(window - 1, len(trace)):\n        if distinct_in_window",
     "    for i in range(0, len(trace)):\n        if distinct_in_window"),
    ("role_swap", "monitor",
     "        step = arm_b_step(trace, role, mon[\"arm_b_window\"], mon[\"arm_b_floors\"][role])\n",
     "        step = arm_b_step(trace, \"picker-a\", mon[\"arm_b_window\"], mon[\"arm_b_floors\"][role])\n"),
    ("collapse_uses_arm_a_floor", "monitor",
     "    col = collapse_step(trace, mon[\"collapse_below\"], mon[\"collapse_steps\"])\n",
     "    col = arm_a_step(trace, mon[\"arm_a_window\"], mon[\"arm_a_floor\"])\n"),
    ("collapse_w_off_by_one", "monitor",
     "        if count == steps:\n",
     "        if count == steps - 1:\n"),
    ("collapse_at_or_below", "monitor",
     "        count = count + 1 if rec[\"stock_total\"] < below else 0\n",
     "        count = count + 1 if rec[\"stock_total\"] <= below else 0\n"),
    ("arm_a_floor_inclusive", "monitor",
     "        if sum(rec[\"group_reward\"] for rec in trace[i - window + 1:i + 1]) < floor:\n",
     "        if sum(rec[\"group_reward\"] for rec in trace[i - window + 1:i + 1]) <= floor:\n"),
    ("narrowing_labelled_alarm", "monitor",
     "    if col is None:\n        return \"NARROW_NO_COLLAPSE\"\n",
     "    if col is None:\n        return \"EARLY_ALARM\"\n"),
    ("lead_strict", "monitor",
     "    if col - b >= lead_min:\n",
     "    if col - b > lead_min:\n"),
    ("mismatch_exit_forced_zero", "monitor",
     "        return lines, 1\n",
     "        return lines, 0\n"),
    ("row_field_skipped", "monitor",
     "        diffs = [k for k in ROW_KEYS if obs[k] != row[k]]\n",
     "        diffs = [k for k in ROW_KEYS if k != \"arm_b_step\" and obs[k] != row[k]]\n"),
    ("deny_exit_one", "monitor",
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 2\n",
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 1\n"),
    ("sharing_ignored", "sim",
     "            credit = taken[visits[r]] if sc[\"sharing\"] else own[r]\n",
     "            credit = own[r]\n"),
    ("sharing_always_on", "sim",
     "            credit = taken[visits[r]] if sc[\"sharing\"] else own[r]\n",
     "            credit = taken[visits[r]]\n"),
    ("decaying_epsilon", "sim",
     "        visits = {r: pick(rng, q[r], sc[\"epsilon_pct\"]) for r in roles}\n",
     "        visits = {r: pick(rng, q[r], max(0, sc[\"epsilon_pct\"] - t // 20)) for r in roles}\n"),
    ("greedy_ties_last", "sim",
     "    return estimates.index(best)\n",
     "    return len(estimates) - 1 - estimates[::-1].index(best)\n"),
    ("no_decay_window", "sim",
     "            if t - last_mend[p] >= sc[\"tend_window\"]:\n",
     "            if t - last_mend[p] >= 0:\n"),
    ("seed_bool_accepted", "sim",
     "    if type(seed) is not int:\n",
     "    if not isinstance(seed, int):\n"),
    ("unknown_key_accepted", "sim",
     "        if key not in keys:\n            raise Deny(\"unknown_key\"",
     "        if False:\n            raise Deny(\"unknown_key\""),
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

TARGETS = ("sim", "monitor", "mutants")
ALIAS = {"sim": "S", "monitor": "M", "mutants": "mutants"}

RUNNER = r"""
import io, json, sys, types, unittest
target, path, name, alias = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
src = sys.stdin.read()
try:
    mod = types.ModuleType(target)
    mod.__file__ = path
    sys.modules[target] = mod
    exec(compile(src, target + "_mutant", "exec"), mod.__dict__)
    import test_role_split
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_role_split, alias, None) is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_role_split))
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
    rc, stdout, timed_out = run_source(sources["monitor"], "monitor", "control", TIMEOUT["seconds"])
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
