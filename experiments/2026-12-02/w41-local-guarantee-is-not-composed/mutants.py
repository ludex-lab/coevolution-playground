"""Targeted mutants, applied in memory only; no file on disk is edited.

Each mutant is an independent copy: one module (composed_gate, oracle or this
runner) is replaced by a mutated source inside a fresh child `python3 -B`
that then runs test_composed_gate. The child prints the load marker
`PROBE_LOADED <mutant>` only after the mutated module is the one the tests
import. Verdicts, counted separately: KILLED-behaviour (a test assertion
failed), CRASH (load failure, missing load marker, or test errors only; not a
kill), TIMEOUT (on_expiry DENY; not a kill), SURVIVED. The runner first runs
the unmutated suite as a control, which must survive, and exits 2 otherwise.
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
MARKER = "PROBE_LOADED"

REQUIRED = ("a_sums_joint", "b_ignores_joint", "boundary_flip", "type_check_dropped",
            "expiry_not_deny", "timeout_counts_as_kill", "crash_counts_as_kill",
            "local_boundary_flip", "b_skips_local", "b_shared_before_local",
            "float_sum_rounded", "nan_accepted", "negative_accepted",
            "subclass_accepted", "compare_before_type")

G = "composed_gate"
MUTANTS = [
    ("a_sums_joint", G,
     "            return \"FAIL\", \"local_overrun:\" + comp[\"name\"]\n    return \"PASS\", \"local_ok\"\n",
     "            return \"FAIL\", \"local_overrun:\" + comp[\"name\"]\n"
     "    if sum(c[\"cost\"] for c in plan[\"components\"]) > plan[\"shared_cap\"]:\n"
     "        return \"FAIL\", \"shared_overrun\"\n    return \"PASS\", \"local_ok\"\n"),
    ("b_ignores_joint", G,
     "    if joint_total(plan) > Fraction(plan[\"shared_cap\"]):\n",
     "    if False:\n"),
    ("boundary_flip", G,
     "    if joint_total(plan) > Fraction(plan[\"shared_cap\"]):\n",
     "    if joint_total(plan) >= Fraction(plan[\"shared_cap\"]):\n"),
    ("type_check_dropped", G,
     "    if type(value) is not int and type(value) is not float:\n",
     "    if False:\n"),
    ("expiry_not_deny", G,
     "    if TIMEOUT[\"on_expiry\"] not in ON_EXPIRY_ACCEPTED:\n",
     "    if False:\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED-behaviour\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED-behaviour\"\n"),
    ("local_boundary_flip", G,
     "        if comp[\"cost\"] > comp[\"cap\"]:\n",
     "        if comp[\"cost\"] >= comp[\"cap\"]:\n"),
    ("b_skips_local", G,
     "        if Fraction(comp[\"cost\"]) > Fraction(comp[\"cap\"]):\n",
     "        if False:\n"),
    ("b_shared_before_local", G,
     "    \"\"\"Composed: local caps first, then the joint total against the shared cap.\"\"\"\n",
     "    \"\"\"Composed: local caps first, then the joint total against the shared cap.\"\"\"\n"
     "    if joint_total(plan) > Fraction(plan[\"shared_cap\"]):\n        return \"FAIL\", \"shared_overrun\"\n"),
    ("float_sum_rounded", G,
     "    return sum((Fraction(comp[\"cost\"]) for comp in plan[\"components\"]), Fraction(0))\n",
     "    return Fraction(math.fsum(comp[\"cost\"] for comp in plan[\"components\"]))\n"),
    ("nan_accepted", G,
     "        if not math.isfinite(value):\n",
     "        if False:\n"),
    ("negative_accepted", G,
     "    if value < 0:\n        raise Deny(\"negative\"",
     "    if False:\n        raise Deny(\"negative\""),
    ("subclass_accepted", G,
     "    if type(value) is not int and type(value) is not float:\n",
     "    if not isinstance(value, (int, float)):\n"),
    ("compare_before_type", G,
     "    \"\"\"Exactly int or float, finite, not negative, at most MAX_AMOUNT. Type first.\"\"\"\n",
     "    \"\"\"Exactly int or float, finite, not negative, at most MAX_AMOUNT. Type first.\"\"\"\n"
     "    if value > MAX_AMOUNT:\n        raise Deny(\"out_of_range\", \"%s is above %d\" % (where, MAX_AMOUNT))\n"),
    ("negative_zero_accepted", G,
     "        if math.copysign(1.0, value) < 0.0:\n",
     "        if False:\n"),
    ("range_cap_off", G,
     "    if value > MAX_AMOUNT:\n",
     "    if value > MAX_AMOUNT + 1:\n"),
    ("name_subclass_accepted", G,
     "    if type(value) is not str:\n        raise Deny(\"bad_type\", \"%s must be a str\" % where)\n",
     "    if not isinstance(value, str):\n        raise Deny(\"bad_type\", \"%s must be a str\" % where)\n"),
    ("component_order_unchecked", G,
     "            if name != COMPONENTS[j]:\n",
     "            if name not in COMPONENTS:\n"),
    ("duplicate_key_passes", G,
     "        if key in out:\n            raise Deny(\"duplicate_key\"",
     "        if False:\n            raise Deny(\"duplicate_key\""),
    ("duplicate_plan_id_passes", G,
     "        if pid in ids:\n",
     "        if False:\n"),
    ("compare_ignores_reasons", G,
     "        elif observed[key] != declared[key]:\n",
     "        elif (observed[key][0], observed[key][2]) != (declared[key][0], declared[key][2]):\n"),
    ("compare_same_ids_only", G,
     "    for key in sorted(set(declared) | set(observed)):\n",
     "    for key in sorted(set(declared) & set(observed)):\n"),
    ("gate_exit_on_mismatch", G,
     "    return render(world, observed, problems), (0 if not problems else 1)\n",
     "    return render(world, observed, problems), 0\n"),
    ("deny_exit_one", G,
     "        sys.stderr.write(\"DENY %s: %s\\n\" % (exc.code, detail))\n        return 2\n",
     "        sys.stderr.write(\"DENY %s: %s\\n\" % (exc.code, detail))\n        return 1\n"),
    ("pin_check_off", G,
     "        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:\n",
     "        if len(data) != size:\n"),
    ("depth_cap_off", G,
     "    if depth_of(obj) > MAX_JSON_DEPTH:\n",
     "    if depth_of(obj) > MAX_JSON_DEPTH + 1:\n"),
    ("oracle_boundary_flip", "oracle",
     "    shared_ok = all(m >= 0 for m in prefix_margins(plan))\n",
     "    shared_ok = all(m > 0 for m in prefix_margins(plan))\n"),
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
    import test_composed_gate
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_composed_gate, target, None) is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_composed_gate))
print(json.dumps({"failures": len(res.failures), "errors": len(res.errors),
                  "failed": sorted(t.id().rsplit(".", 1)[1] for t, _ in res.failures),
                  "errored": sorted(t.id().rsplit(".", 1)[1] for t, _ in res.errors)}))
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
    for target in ("composed_gate", "oracle", "mutants"):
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
