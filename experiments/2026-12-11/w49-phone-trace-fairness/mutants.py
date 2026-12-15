"""Targeted mutants of fairness.py (and of this runner), applied in memory only; no file on disk is edited.

Each mutated source replaces one module inside a fresh child `python3 -B` that runs test_fairness. After the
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

REQUIRED = ("delete_check_1", "delete_check_2", "delete_check_3", "delete_check_4", "delete_check_5",
            "delete_check_6", "answer_filters_worlds", "hold_exits_zero", "skip_slot_tell", "skip_channel_necessity",
            "timeout_counts_as_kill", "crash_counts_as_kill", "missing_probe_is_kill")

MUTANTS = [
    ("delete_check_1", "fairness", "    check_consistency,\n", ""),
    ("delete_check_2", "fairness", "    check_tell,\n", ""),
    ("delete_check_3", "fairness", "    check_slot_tell,\n", ""),
    ("delete_check_4", "fairness", "    check_fewer,\n", ""),
    ("delete_check_5", "fairness", "    check_channels,\n", ""),
    ("delete_check_6", "fairness", "    check_path,\n", ""),
    ("answer_filters_worlds", "fairness",
     "    return list(itertools.product(*case[\"slots\"].values()))\n",
     "    return [w for w in itertools.product(*case[\"slots\"].values()) if w == case[\"answer\"]]\n"),
    ("hold_exits_zero", "fairness",
     "    return 0 if line.startswith(\"FAIR\") else 1\n",
     "    return 0 if line.startswith((\"FAIR\", \"HOLD\")) else 1\n"),
    ("skip_slot_tell", "fairness",
     "            if len(values) == 1:\n",
     "            if len(values) == 0:\n"),
    ("skip_channel_necessity", "fairness",
     "        if len(rest) == 1:\n            return \"HOLD channel_not_needed",
     "        if False:\n            return \"HOLD channel_not_needed"),
    ("ambiguous_counted_as_unique", "fairness",
     "    if len(rest) > 1:\n        return \"HOLD ambiguous",
     "    if len(rest) > 2:\n        return \"HOLD ambiguous"),
    ("slot_tell_reports_last", "fairness",
     "        return \"HOLD slot_tell=%s\" % min(hits)\n",
     "        return \"HOLD slot_tell=%s\" % max(hits)\n"),
    ("eliminate_read_as_require", "fairness",
     "            admits[name] = set(slots[name]) - set(val)\n",
     "            admits[name] = set(val)\n"),
    ("items_cap_off_by_one", "fairness",
     "    if len(value) > MAX_ITEMS:\n",
     "    if len(value) > MAX_ITEMS + 1:\n"),
    ("worlds_cap_off_by_one", "fairness",
     "    if worlds > MAX_WORLDS:\n",
     "    if worlds >= MAX_WORLDS:\n"),
    ("time_24_accepted", "fairness",
     "([01][0-9]|2[0-3])",
     "([01][0-9]|2[0-4])"),
    ("bom_accepted", "fairness",
     "    if raw.startswith(b\"\\xef\\xbb\\xbf\"):\n",
     "    if False:\n"),
    ("duplicate_key_accepted", "fairness",
     "        if key in out:\n            raise Deny(\"duplicate_json_key\"",
     "        if False:\n            raise Deny(\"duplicate_json_key\""),
    ("mixed_atom_accepted", "fairness",
     "    if \"eliminate\" in atom and \"require\" in atom:\n",
     "    if False:\n"),
    ("declared_in_case_unchecked", "fairness",
     "        if key in doc:\n            raise Deny(\"declared_in_case\"",
     "        if False:\n            raise Deny(\"declared_in_case\""),
    ("target_count_unchecked", "fairness",
     "    if count != 3:\n",
     "    if False:\n"),
    ("deny_exit_one", "fairness",
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 2\n",
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 1\n"),
    ("counter_skipped", "fairness",
     "                STATS[\"world_eval_calls\"] += 1\n",
     ""),
    ("memo_disabled", "fairness",
     "        if key not in self.memo:\n",
     "        if True:\n"),
    ("deep_nesting_uncaught", "fairness",
     "    except (RecursionError, OverflowError) as exc:\n",
     "    except OverflowError as exc:\n"),
    ("oversize_limit_is_inclusive", "fairness",
     "    if len(raw) > MAX_BYTES:\n",
     "    if len(raw) >= MAX_BYTES:\n"),
    ("slot_tell_skips_last_slot", "fairness",
     "        for k, name in enumerate(names):\n",
     "        for k, name in enumerate(names[:-1]):\n"),
    ("tell_reports_last_id", "fairness",
     "    for iid in ctx[\"ids\"]:\n        if len(ctx[\"survivors\"]([iid])) == 1:\n",
     "    for iid in reversed(ctx[\"ids\"]):\n        if len(ctx[\"survivors\"]([iid])) == 1:\n"),
    ("fewer_reports_last_pair", "fairness",
     "    for pair in itertools.combinations(ctx[\"ids\"], 2):\n",
     "    for pair in reversed(list(itertools.combinations(ctx[\"ids\"], 2))):\n"),
    ("answer_compared_as_sorted_values", "fairness",
     "    if rest[0] != ctx[\"case\"][\"answer\"]:\n",
     "    if sorted(rest[0]) != sorted(ctx[\"case\"][\"answer\"]):\n"),
    ("deny_detail_not_one_line", "fairness",
     "        self.detail = one_line(detail)\n",
     "        self.detail = detail\n"),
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

TARGETS = ("fairness", "mutants")
ALIAS = {"fairness": "F", "mutants": "mutants"}

RUNNER = r"""
import io, json, sys, types, unittest
target, path, name, alias = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
src = sys.stdin.read()
try:
    mod = types.ModuleType(target)
    mod.__file__ = path
    sys.modules[target] = mod
    exec(compile(src, target + "_mutant", "exec"), mod.__dict__)
    import test_fairness
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_fairness, alias, None) is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_fairness))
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
    rc, stdout, timed_out = run_source(sources["fairness"], "fairness", "control", TIMEOUT["seconds"])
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
