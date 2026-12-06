"""Targeted mutants, applied in memory only; no file on disk is edited.

Each mutated source replaces one module (lineage or this runner) inside a fresh
child `python3 -B` that runs test_lineage. The child prints `PROBE_LOADED <name>`
only after it has confirmed that the mutated module is the one the tests import.
Verdicts, counted separately: KILLED-behaviour (a test assertion failed), CRASH
(load failure, missing probe, or test errors only; not a kill), TIMEOUT (a
timeout is DENY; not a kill), SURVIVED. The unmutated control runs first and
must survive, otherwise the runner exits 2. Exit 0 only when every mutant is
KILLED-behaviour. A crash or a timeout is never a kill.
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
LOAD_FAILED = 97

REQUIRED = ("backtick_only", "bare_n_as_edge", "drop_path_slugs", "later_counts_as_parent",
            "unresolved_counted", "substring_match", "self_edge", "unmapped_pr_counted",
            "order_unknown_counted", "pin_check_off", "timeout_counts_as_kill",
            "crash_counts_as_kill", "probe_unchecked")

L = "lineage"
MUTANTS = [
    ("backtick_only", L,
     "COUNTED_KINDS = (\"backtick\", \"plain\", \"path\")\n",
     "COUNTED_KINDS = (\"backtick\",)\n"),
    ("bare_n_as_edge", L,
     "PR_RE = re.compile(r\"(?<![A-Za-z0-9])PR #([1-9][0-9]{0,5})(?![0-9])\")\n",
     "PR_RE = re.compile(r\"#([1-9][0-9]{0,5})(?![0-9])\")\n"),
    ("drop_path_slugs", L,
     "COUNTED_KINDS = (\"backtick\", \"plain\", \"path\")\n",
     "COUNTED_KINDS = (\"backtick\", \"plain\")\n"),
    ("later_counts_as_parent", L,
     "    return OK if a < b else CITES_LATER\n",
     "    return OK\n"),
    ("unresolved_counted", L,
     "UNRESOLVED = \"unresolved\"\n",
     "UNRESOLVED = \"ok\"\n"),
    ("substring_match", L,
     "    return [(m.start(), m.group(0)) for m in NAME_RE.finditer(text)]\n",
     "    out = []\n    for slug in sorted(landed):\n        pos = text.find(slug)\n"
     "        while pos != -1:\n            out.append((pos, slug))\n            pos = text.find(slug, pos + 1)\n"
     "    return sorted(out)\n"),
    ("self_edge", L,
     "            if name == citing:\n                continue\n",
     "            if False:\n                continue\n"),
    ("unmapped_pr_counted", L,
     "                    row = (citing, UNRESOLVED, \"PR#%d\" % ref[1])\n",
     "                    row = (citing, OK, \"PR#%d\" % ref[1])\n"),
    ("order_unknown_counted", L,
     "        return ORDER_UNKNOWN\n",
     "        return OK\n"),
    ("pin_check_off", L,
     "        if digest != want:\n",
     "        if False:\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED-behaviour\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED-behaviour\"\n"),
    ("probe_unchecked", "mutants",
     "    if (\"PROBE_LOADED %s\" % name) not in lines:\n        return \"CRASH\"\n",
     "    if False:\n        return \"CRASH\"\n"),
    ("unmapped_counted", L,
     "UNMAPPED = \"unmapped\"\n",
     "UNMAPPED = \"ok\"\n"),
    ("prefix_unchecked", L,
     "            if prefix not in prefixes:\n",
     "            if False:\n"),
    ("timeout_ignored", L,
     "        if time.monotonic() >= self.deadline:\n",
     "        if False:\n"),
    ("deny_exit_one", L,
     "EXIT_DENY = 2\n",
     "EXIT_DENY = 1\n"),
    ("mismatch_exits_zero", L,
     "EXIT_MISMATCH = 1\n",
     "EXIT_MISMATCH = 0\n"),
    ("order_swap_tolerated", L,
     "    return observed == declared\n",
     "    return sorted(observed) == sorted(declared)\n"),
    ("unpinned_tolerated", L,
     "        if rel not in pins:\n",
     "        if False:\n"),
    ("unknown_key_tolerated", L,
     "        if key not in want:\n",
     "        if False:\n"),
    ("duplicate_key_tolerated", L,
     "        if key in seen:\n",
     "        if False:\n"),
    ("pr_not_mapped_via_landed", L,
     "                if len(slugs) != 1:\n",
     "                if len(slugs) < 1:\n"),
    ("path_kind_dropped", L,
     "    if before == \"/\" or after == \"/\":\n        return \"path\"\n",
     "    if False:\n        return \"path\"\n"),
    ("table_not_sorted", L,
     "    rows = sorted(evidence, key=lambda r: (r[0], r[2], r[1]))\n",
     "    rows = list(evidence)\n"),
    ("date_order_ignored", L,
     "    a = (landed[cited][\"date\"], landed[cited][\"pr\"])\n    b = (landed[citing][\"date\"], landed[citing][\"pr\"])\n",
     "    a = (landed[cited][\"pr\"],)\n    b = (landed[citing][\"pr\"],)\n"),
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
    import test_lineage
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_lineage, target, None) is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_lineage))
print(json.dumps({"failures": len(res.failures), "errors": len(res.errors),
                  "failed": len(res.failures), "errored": len(res.errors)}))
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
        sys.stderr.write("DENY timeout: TIMEOUT on_expiry must be DENY\n")
        return 2
    sources = {}
    for target in ("lineage", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY bad_json: mutant names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["lineage"], "lineage", "control", TIMEOUT["seconds"])
    control = classify(rc, stdout, timed_out, "control")
    if control != "SURVIVED":
        sys.stderr.write("DENY bad_json: the unmutated suite does not pass (%s)\n" % control)
        return 2
    print("%-17s %-26s %-9s probe:yes" % ("SURVIVED", "control", "unmutated"))
    verdicts = []
    for name, target, old, new in MUTANTS:
        if sources[target].count(old) != 1:
            sys.stderr.write("DENY bad_json: mutant %s fragment is not unique in %s.py\n" % (name, target))
            return 2
        rc, stdout, timed_out = run_source(sources[target].replace(old, new), target, name, TIMEOUT["seconds"])
        verdict = classify(rc, stdout, timed_out, name)
        verdicts.append(verdict)
        lines = stdout.strip().splitlines() if isinstance(stdout, str) else []
        probe = "yes" if ("PROBE_LOADED %s" % name) in lines else "no"
        detail = lines[-1] if lines and verdict != "TIMEOUT" else ""
        print("%-17s %-26s %-9s probe:%s %s" % (
            verdict, name, "required" if name in REQUIRED else "extra", probe, detail))
    counts = tally(verdicts)
    print("killed-behaviour %d / crash %d / timeout %d / survived %d (of %d; required %d; control survived)" % (
        counts["KILLED-behaviour"], counts["CRASH"], counts["TIMEOUT"], counts["SURVIVED"],
        len(verdicts), len(REQUIRED)))
    return 0 if all(is_killed(v) for v in verdicts) else 1


if __name__ == "__main__":
    sys.exit(main())
