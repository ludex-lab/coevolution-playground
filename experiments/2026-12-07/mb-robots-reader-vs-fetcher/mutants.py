"""Targeted mutants, applied in memory only; no file on disk is edited.

Each mutated source replaces one module (robots_gate or this runner) inside a
fresh child `python3 -B` that runs test_robots_gate. The child prints the probe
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

REQUIRED = ("b_only_checks_readers", "wildcard_ignored", "unknown_counted_as_violation",
            "latest_version_not_in_force", "boundary_off_by_one", "retrieval_attributed_to_crawler",
            "mismatch_exit_zero", "fail_label_swapped",
            "timeout_counts_as_kill", "crash_counts_as_kill", "probe_unchecked")

G = "robots_gate"
MUTANTS = [
    ("b_only_checks_readers", G,
     "    token = ua\n",
     "    token = ua\n    if not read_before(world, row[\"site\"], ua, row[\"ts\"]):\n        return PASS, OK_LABEL\n"),
    ("wildcard_ignored", G,
     "    lines = []\n    for group in groups:\n",
     "    lines = []\n    for group in [g for g in groups if \"*\" not in g[\"agents\"]]:\n"),
    ("unknown_counted_as_violation", G,
     "        return UNKNOWN, UNATTRIBUTED_AGENT\n",
     "        return FAIL, UNATTRIBUTED_AGENT\n"),
    ("latest_version_not_in_force", G,
     "    chosen = None\n    for version in world.versions[site]:\n        if version[\"effective_from\"] <= ts:\n            chosen = version\n    return chosen\n",
     "    return world.versions[site][-1]\n"),
    ("boundary_off_by_one", G,
     "        if version[\"effective_from\"] <= ts:\n",
     "        if version[\"effective_from\"] < ts:\n"),
    ("retrieval_attributed_to_crawler", G,
     "    token = ua\n",
     "    token = [t for t, p in world.token_provider.items() if p == provider][0]\n"),
    ("mismatch_exit_zero", G,
     "    return render(table, problems), (0 if not problems else 1)\n",
     "    return render(table, problems), 0\n"),
    ("fail_label_swapped", G,
     "        return FAIL, BLOCKED_BY_WILDCARD\n",
     "        return FAIL, FETCHER_NEVER_READ_DIRECTIVE\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED-behaviour\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED-behaviour\"\n"),
    ("probe_unchecked", "mutants",
     "    if (\"PROBE_LOADED %s\" % name) not in lines:\n        return \"CRASH\"\n",
     "    if False:\n        return \"CRASH\"\n"),
    ("never_read_label_swapped", G,
     "    return FAIL, FETCHER_NEVER_READ_DIRECTIVE\n",
     "    return FAIL, BLOCKED_BY_WILDCARD\n"),
    ("disobeyed_label_dropped", G,
     "    if read_before(world, row[\"site\"], ua, row[\"ts\"]):\n        return FAIL, DISOBEYED_DIRECTIVE\n",
     "    if False:\n        return FAIL, DISOBEYED_DIRECTIVE\n"),
    ("a_considers_every_fetch", G,
     "    if not read_before(world, row[\"site\"], row[\"ua\"], row[\"ts\"]):\n        return PASS, \"no\"\n",
     "    if False:\n        return PASS, \"no\"\n"),
    ("read_after_fetch_counts", G,
     "    return first is not None and first <= ts\n",
     "    return first is not None\n"),
    ("read_must_be_strictly_before", G,
     "    return first is not None and first <= ts\n",
     "    return first is not None and first < ts\n"),
    ("unknown_key_accepted", G,
     "        if key not in required:\n",
     "        if False:\n"),
    ("duplicate_row_id_passes", G,
     "        if rid in ids:\n",
     "        if False:\n"),
    ("overlap_unchecked", G,
     "            if a in b or b in a:\n",
     "            if False:\n"),
    ("deny_exit_one", G,
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 2\n",
     "        err.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 1\n"),
    ("timeout_value_unchecked", G,
     "    if obj[\"TIMEOUT\"] != TIMEOUT or type(obj[\"TIMEOUT\"].get(\"seconds\")) is not int:\n",
     "    if False:\n"),
    ("label_unchecked", G,
     "    if obj[\"label\"] != LABEL:\n",
     "    if False:\n"),
    ("float_accepted", G,
     "parse_float=reject_float,\n                          object_pairs_hook=no_duplicates)",
     "object_pairs_hook=no_duplicates)"),
    ("bool_accepted_as_int", G,
     "    if type(value) is not int or value < 0:\n",
     "    if not isinstance(value, int) or value < 0:\n"),
    ("declared_enum_unchecked", G,
     "        if type(row[key]) is not str or row[key] not in choices:\n",
     "        if False:\n"),
    ("row_order_ignored", G,
     "    for i in range(max(len(observed), len(declared))):\n",
     "    observed = sorted(observed, key=lambda r: r[\"id\"])\n    declared = sorted(declared, key=lambda r: r[\"id\"])\n"
     "    for i in range(max(len(observed), len(declared))):\n"),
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
    import test_robots_gate
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_robots_gate, "G" if target == "robots_gate" else target, None) is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_robots_gate))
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
    for target in ("robots_gate", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["robots_gate"], "robots_gate", "control", TIMEOUT["seconds"])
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
