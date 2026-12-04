"""Targeted mutants, applied in memory only; no file on disk is edited.

Each mutated source replaces one module (closure_gate or this runner) inside
a fresh child `python3 -B` that runs test_closure_gate. The child prints the
probe `PROBE_LOADED <mutant>` only after it has confirmed that the mutated
module is the one the tests import. Verdicts, counted separately:
KILLED-behaviour (a test assertion failed), CRASH (load failure, missing
probe, or test errors only; not a kill), TIMEOUT (on_expiry DENY; not a
kill), SURVIVED. The runner first runs the unmutated control, which must
survive, and exits 2 otherwise. Exit 0 only when every mutant is
KILLED-behaviour. A crash or a timeout is never a kill.
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
LOAD_FAILED = 97

REQUIRED = ("absent_means_closed_in_b", "selection_check_dropped", "completion_check_dropped",
            "display_filter_ignored", "identity_check_dropped", "b_reads_source_says_fixed",
            "type_check_dropped", "expiry_not_deny", "row_swap_tolerated",
            "timeout_counts_as_kill", "crash_counts_as_kill", "probe_unchecked")

G = "closure_gate"
MUTANTS = [
    ("absent_means_closed_in_b", G,
     "    if row[\"file_selected\"] is not True:\n",
     "    return CLOSED, \"evidence_complete\"\n    if row[\"file_selected\"] is not True:\n"),
    ("selection_check_dropped", G,
     "    if row[\"file_selected\"] is not True:\n",
     "    if False:\n"),
    ("completion_check_dropped", G,
     "    if row[\"scan_completed\"] is not True:\n",
     "    if False:\n"),
    ("display_filter_ignored", G,
     "    if row[\"display_filter_hides\"] is not False:\n",
     "    if False:\n"),
    ("identity_check_dropped", G,
     "    if ident == PRESENT:\n",
     "    if False:\n"),
    ("b_reads_source_says_fixed", G,
     "    ident = row[\"identity_tracked\"]\n",
     "    if row[\"source_says_fixed\"]:\n        return CLOSED, \"evidence_complete\"\n"
     "    ident = row[\"identity_tracked\"]\n"),
    ("type_check_dropped", G,
     "    if type(value) is not str:\n        raise Deny(\"bad_type\", \"%s must be a str\" % where)\n",
     "    if not isinstance(value, str):\n        raise Deny(\"bad_type\", \"%s must be a str\" % where)\n"),
    ("expiry_not_deny", G,
     "    if cfg[\"on_expiry\"] not in ON_EXPIRY_ACCEPTED:\n",
     "    if False:\n"),
    ("row_swap_tolerated", G,
     "    \"\"\"Row-by-row compare, in order; a swap with equal counts still differs.\"\"\"\n",
     "    if sorted(r[1:] for r in observed) == sorted(r[1:] for r in declared):\n        return []\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED-behaviour\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED-behaviour\"\n"),
    ("probe_unchecked", "mutants",
     "    if (\"PROBE_LOADED %s\" % name) not in lines:\n        return \"CRASH\"\n",
     "    if False:\n        return \"CRASH\"\n"),
    ("missing_selection_passes", G,
     "    if row[\"file_selected\"] is not True:\n",
     "    if row[\"file_selected\"] is False:\n"),
    ("missing_completion_passes", G,
     "    if row[\"scan_completed\"] is not True:\n",
     "    if row[\"scan_completed\"] is False:\n"),
    ("missing_filter_passes", G,
     "    if row[\"display_filter_hides\"] is not False:\n",
     "    if row[\"display_filter_hides\"] is True:\n"),
    ("identity_null_closes", G,
     "    if ident != GONE:\n",
     "    if False:\n"),
    ("reopen_as_closed", G,
     "        return REOPEN, \"identity_still_present\"\n",
     "        return CLOSED, \"evidence_complete\"\n"),
    ("listed_not_open_in_b", G,
     "    if row[\"after_report_lists\"]:\n        return OPEN, \"still_listed\"\n    if row[\"file_selected\"]",
     "    if row[\"file_selected\"]"),
    ("a_reads_records", G,
     "    return CLOSED, \"absent_from_report\"\n",
     "    return arm_b(row)[0], \"absent_from_report\"\n"),
    ("int_as_record", G,
     "    if value is not None and type(value) is not bool:\n",
     "    if value not in (None, True, False):\n"),
    ("strict_bool_loose", G,
     "    if type(value) is not bool:\n",
     "    if value not in (True, False):\n"),
    ("identity_subclass", G,
     "    if type(value) is not str:\n        raise Deny(\"bad_type\", \"%s must be gone, present or null\" % where)\n",
     "    if not isinstance(value, str):\n        raise Deny(\"bad_type\", \"%s must be gone, present or null\" % where)\n"),
    ("duplicate_id_passes", G,
     "        if row[\"finding_id\"] in ids:\n",
     "        if False:\n"),
    ("unknown_key_accepted", G,
     "    if sorted(obj) != sorted(want):\n",
     "    if any(k not in obj for k in want):\n"),
    ("key_type_unchecked", G,
     "        if type(k) is not str:\n",
     "        if False:\n"),
    ("nan_literal_accepted", G,
     "        raise Deny(\"non_finite\", \"%s contains %s\" % (where, name))\n",
     "        return float(name)\n"),
    ("order_ignored", G,
     "    for i in range(max(len(observed), len(declared))):\n",
     "    observed, declared = sorted(observed), sorted(declared)\n"
     "    for i in range(max(len(observed), len(declared))):\n"),
    ("gate_exit_on_mismatch", G,
     "    return render(world, observed, problems), (0 if not problems else 1)\n",
     "    return render(world, observed, problems), 0\n"),
    ("deny_exit_one", G,
     "        sys.stderr.write(\"DENY %s: %s\\n\" % (exc.code, detail))\n        return 2\n",
     "        sys.stderr.write(\"DENY %s: %s\\n\" % (exc.code, detail))\n        return 1\n"),
    ("pin_check_off", G,
     "        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:\n",
     "        if len(data) != size:\n"),
    ("before_found_unchecked", G,
     "    if row[\"before_found\"] is not True:\n",
     "    if False:\n"),
    ("cr_accepted", G,
     "    if b\"\\r\" in data:\n",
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
    import test_closure_gate
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_closure_gate, "G" if target == "closure_gate" else target, None) is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_closure_gate))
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
    for target in ("closure_gate", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["closure_gate"], "closure_gate", "control", TIMEOUT["seconds"])
    control = classify(rc, stdout, timed_out, "control")
    if control != "SURVIVED":
        sys.stderr.write("DENY control: the unmutated suite does not pass (%s)\n" % control)
        return 2
    print("%-17s %-28s %-8s %s" % ("SURVIVED", "control", "unmutated", "probe:yes"))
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
        print("%-17s %-28s %-8s probe:%s %s" % (
            verdict, name, "required" if name in REQUIRED else "extra", probe, detail))
    counts = tally(verdicts)
    print("killed-behaviour %d / crash %d / timeout %d / survived %d (of %d; required %d; control survived)" % (
        counts["KILLED-behaviour"], counts["CRASH"], counts["TIMEOUT"], counts["SURVIVED"],
        len(verdicts), len(REQUIRED)))
    return 0 if all(is_killed(v) for v in verdicts) else 1


if __name__ == "__main__":
    sys.exit(main())
