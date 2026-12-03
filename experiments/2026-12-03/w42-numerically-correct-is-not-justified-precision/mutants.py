"""Targeted mutants, applied in memory only; no file on disk is edited.

Each mutant is an independent copy: one module (precision_gate, oracle or
this runner) is replaced by a mutated source inside a fresh child
`python3 -B` that then runs test_precision_gate. The child prints the load
marker `PROBE_LOADED <mutant>` only after the mutated module is the one the
tests import. Verdicts, counted separately: KILLED-behaviour (a test
assertion failed), CRASH (load failure, missing load marker, or test errors
only; not a kill), TIMEOUT (on_expiry DENY; not a kill), SURVIVED. The
runner first runs the unmutated suite as a control, which must survive, and
exits 2 otherwise. Exit 0 only when every mutant is KILLED-behaviour. A
crash or a timeout is never a kill.
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
LOAD_FAILED = 97
MARKER = "PROBE_LOADED"

REQUIRED = ("a_counts_digits", "b_numeric_only", "add_uses_sf_rule", "mul_uses_dp_rule",
            "exact_counts_as_measured", "trailing_zero_counts_sig", "leading_zero_counts_sig",
            "tie_half_even", "ambiguous_passes", "bool_accepted", "type_check_dropped",
            "expiry_not_deny", "table_compare_counts_only", "timeout_counts_as_kill",
            "crash_counts_as_kill")

G = "precision_gate"
MUTANTS = [
    ("a_counts_digits", G,
     "    if not numerically_correct(case):\n        return \"FAIL\", \"wrong_value\"\n    return \"PASS\", \"numerically_correct\"\n",
     "    if not numerically_correct(case):\n        return \"FAIL\", \"wrong_value\"\n"
     "    if arm_b(case)[0] != \"PASS\":\n        return \"FAIL\", \"wrong_value\"\n    return \"PASS\", \"numerically_correct\"\n"),
    ("b_numeric_only", G,
     "    if is_ambiguous(case[\"reported\"]) or any(is_ambiguous(t) for t in measured(case)):\n",
     "    return \"PASS\", \"justified\"\n"
     "    if is_ambiguous(case[\"reported\"]) or any(is_ambiguous(t) for t in measured(case)):\n"),
    ("add_uses_sf_rule", G,
     "    if case[\"op\"] in (\"mul\", \"div\"):\n        return \"sf\"",
     "    if case[\"op\"] in (\"mul\", \"div\", \"add\", \"sub\"):\n        return \"sf\""),
    ("mul_uses_dp_rule", G,
     "    if case[\"op\"] in (\"mul\", \"div\"):\n        return \"sf\"",
     "    if case[\"op\"] in (\"div\",):\n        return \"sf\""),
    ("exact_counts_as_measured", G,
     "    if not case[\"a_exact\"]:\n",
     "    if True:\n"),
    ("trailing_zero_counts_sig", G,
     "    return digits.lstrip(\"0\").endswith(\"0\")\n",
     "    return False\n"),
    ("leading_zero_counts_sig", G,
     "    return len(digits.lstrip(\"0\"))\n",
     "    return len(digits)\n"),
    ("tie_half_even", G,
     "TIE_ROUNDS_UP = True\n",
     "TIE_ROUNDS_UP = False\n"),
    ("ambiguous_passes", G,
     "        return \"ESCALATE\", \"ambiguous_trailing_zeros\"\n",
     "        return \"PASS\", \"justified\"\n"),
    ("bool_accepted", G,
     "    if type(value) is not str:\n        raise Deny(\"%s must be a decimal string\" % where)\n",
     "    if type(value) is not str and type(value) is not bool:\n        raise Deny(\"%s must be a decimal string\" % where)\n"),
    ("type_check_dropped", G,
     "    if type(value) is not str:\n        raise Deny(\"%s must be a decimal string\" % where)\n",
     "    if False:\n        raise Deny(\"%s must be a decimal string\" % where)\n"),
    ("expiry_not_deny", G,
     "    if type(expiry) is not str or expiry not in ON_EXPIRY_ACCEPTED:\n",
     "    if False:\n"),
    ("table_compare_counts_only", G,
     "    problems = compare(observed, declared)\n",
     "    problems = [] if sorted((r[1], r[3]) for r in observed) == sorted((r[1], r[3]) for r in declared) else compare(observed, declared)\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED-behaviour\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED-behaviour\"\n"),
    ("subclass_accepted", G,
     "    if type(value) is not str:\n        raise Deny(\"%s must be a decimal string\" % where)\n",
     "    if not isinstance(value, str):\n        raise Deny(\"%s must be a decimal string\" % where)\n"),
    ("unicode_digits_accepted", G,
     "NUMBER_RE = re.compile(r\"-?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?(?:[eE]-?[0-9]{1,2})?\", re.ASCII)\n",
     "NUMBER_RE = re.compile(r\"-?(?:0|[1-9]\\d*)(?:\\.\\d+)?(?:[eE]-?\\d{1,2})?\")\n"),
    ("cr_check_off", G,
     "    if b\"\\r\" in data:\n",
     "    if False:\n"),
    ("exact_flag_int_accepted", G,
     "    if type(value) is not bool:\n        raise Deny(\"%s must be true or false\" % where)\n",
     "    if value not in (True, False):\n        raise Deny(\"%s must be true or false\" % where)\n"),
    ("op_check_dropped", G,
     "    if type(op) is not str or op not in OPS:\n",
     "    if type(op) is not str:\n"),
    ("type_after_compare", G,
     "    if type(op) is not str or op not in OPS:\n",
     "    if op not in OPS or type(op) is not str:\n"),
    ("div_tie_half_even", G,
     "(TIE_ROUNDS_UP or int(quo) % 2 == 1)",
     "(int(quo) % 2 == 1)"),
    ("compare_ignores_reasons", G,
     "        if got != want:\n",
     "        if (got and got[:2] + got[3:4]) != (want and want[:2] + want[3:4]):\n"),
    ("gate_exit_on_mismatch", G,
     "    return render(cases, observed, problems), (0 if not problems else 1)\n",
     "    return render(cases, observed, problems), 0\n"),
    ("deny_exit_one", G,
     "        sys.stderr.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 2\n",
     "        sys.stderr.write(\"DENY %s: %s\\n\" % (exc.code, exc.detail))\n        return 1\n"),
    ("duplicate_key_passes", G,
     "        if key in out:\n            raise Deny(\"duplicate key",
     "        if False:\n            raise Deny(\"duplicate key"),
    ("zero_accepted", G,
     "    if digits.strip(\"0\") == \"\":\n",
     "    if False:\n"),
    ("oracle_tie_toward_zero", "oracle",
     "(gap == Fraction(1, 2) and n > scaled)",
     "(gap == Fraction(1, 2) and n < scaled)"),
    ("oracle_counts_leading_zeros", "oracle",
     "    return len(joined) - i\n",
     "    return len(joined)\n"),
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
    import test_precision_gate
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_precision_gate, target, None) is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_precision_gate))
print(json.dumps({"failures": len(res.failures), "errors": len(res.errors),
                  "failed": sorted(t.id().split(".", 2)[2] for t, _ in res.failures),
                  "errored": sorted(t.id().split(".", 2)[2] for t, _ in res.errors)}))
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
    if ("%s %s" % (MARKER, name)) not in lines:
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


def run_source(source, target, name, timeout=None):
    """Run one in-memory source for `target` through a fresh child test runner."""
    if timeout is None:
        timeout = TIMEOUT["seconds"]
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-c", RUNNER, target, os.path.join(HERE, target + ".py"), name],
            input=source, capture_output=True, text=True, cwd=HERE, timeout=timeout,
        )
        return proc.returncode, proc.stdout, False
    except subprocess.TimeoutExpired:
        return None, "", True


def main():
    if TIMEOUT.get("on_expiry") != "DENY":
        sys.stderr.write("DENY bad_on_expiry: on_expiry must be DENY\n")
        return 2
    sources = {}
    for target in ("precision_gate", "oracle", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources[G], G, "control", TIMEOUT["seconds"])
    if classify(rc, stdout, timed_out, "control") != "SURVIVED":
        sys.stderr.write("DENY control: unmutated suite does not pass (on_expiry=%s)\n" % TIMEOUT["on_expiry"])
        return 2
    print("%-17s %-26s %-9s %s" % ("SURVIVED", "control", "unmutated", "probe-loaded:yes"))
    verdicts = []
    for name, target, old, new in MUTANTS:
        if sources[target].count(old) != 1:
            sys.stderr.write("DENY fragment: mutant %s fragment is not unique in %s.py\n" % (name, target))
            return 2
        rc, stdout, timed_out = run_source(sources[target].replace(old, new), target, name, TIMEOUT["seconds"])
        verdict = classify(rc, stdout, timed_out, name)
        verdicts.append(verdict)
        loaded = "probe-loaded:yes" if ("%s %s" % (MARKER, name)) in stdout.splitlines() else "probe-loaded:no"
        if timed_out:
            detail = "timeout %ds, on_expiry %s" % (TIMEOUT["seconds"], TIMEOUT["on_expiry"])
        else:
            detail = stdout.strip().splitlines()[-1] if stdout.strip() else "rc %s" % rc
        tag = "required" if name in REQUIRED else "extra"
        print("%-17s %-26s %-9s %s %s" % (verdict, name, tag, loaded, detail))
    counts = tally(verdicts)
    req_killed = sum(1 for (n, _, _, _), v in zip(MUTANTS, verdicts) if n in REQUIRED and is_killed(v))
    print("killed-behaviour %d / crash %d / timeout %d / survived %d (of %d; required killed %d of %d; control survived)" % (
        counts["KILLED-behaviour"], counts["CRASH"], counts["TIMEOUT"], counts["SURVIVED"],
        len(MUTANTS), req_killed, len(REQUIRED)))
    return 0 if counts["KILLED-behaviour"] == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
