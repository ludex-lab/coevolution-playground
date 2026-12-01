"""Targeted mutants, applied in memory only; no file on disk is edited.

Each mutated source replaces one module (use_gate or this runner) inside a
child `python3 -B` that runs test_use_gate. The child prints a load marker
`LOAD-MARKER <mutant>` only after the mutated module is the one the tests
import. Verdicts, counted separately: KILLED-behaviour (a test assertion
failed), CRASH (load failure, missing load marker, or test errors only; not a
kill), TIMEOUT (on_expiry DENY; not a kill), SURVIVED. The runner first
confirms the unmutated suite passes (the control) and exits 2 otherwise. Exit
0 only when every mutant is KILLED-behaviour. A crash or timeout is never a
kill.
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
LOAD_FAILED = 97

REQUIRED = ("same_module_ignored", "cross_module_ignored", "self_ref_policy_flip",
            "table_compare_counts_only", "casefold_names", "deleted_module_use_counted",
            "timeout_counts_as_kill", "crash_counts_as_kill",
            # r2: the review's five survivors, the fixed point, and the r1 rule itself
            "self_by_bare_name", "self_casefold", "last_deleted_only", "deleted_prefix",
            "class_deleted_before_self", "fixed_point_single_pass", "r1_rule_deleted_users_gone")

MUTANTS = [
    ("same_module_ignored", "use_gate",
     "            return STILL_USED  # a use in its own module\n",
     "            continue\n"),
    ("cross_module_ignored", "use_gate",
     "        return STILL_USED  # a use from another surviving module\n",
     "        continue\n"),
    ("self_ref_policy_flip", "use_gate",
     "SELF_USE_HOLDS = False\n",
     "SELF_USE_HOLDS = True\n"),
    ("table_compare_counts_only", "use_gate",
     "    \"\"\"Row-by-row, three-column compare over the union of declaration names.\"\"\"\n",
     "    return [] if verdict_counts(observed) == verdict_counts(declared) else [\"verdict counts differ\"]\n"),
    ("casefold_names", "use_gate",
     "    return name\n",
     "    return name.casefold()\n"),
    ("deleted_module_use_counted", "use_gate",
     "        if where in index[\"deleted\"]:\n            if user not in index[\"held\"]:\n                continue\n",
     "        if False:\n            continue\n"),
    ("self_by_bare_name", "use_gate",
     "        if user == decl:\n            if SELF_USE_HOLDS:\n",
     "        if user.split(\".\")[1] == decl.split(\".\")[1]:\n            if SELF_USE_HOLDS:\n"),
    ("self_casefold", "use_gate",
     "        if user == decl:\n            if SELF_USE_HOLDS:\n",
     "        if user.casefold() == decl.casefold():\n            if SELF_USE_HOLDS:\n"),
    ("last_deleted_only", "use_gate",
     "\"deleted\": frozenset(deleted),",
     "\"deleted\": frozenset(deleted[-1:]),"),
    ("deleted_prefix", "use_gate",
     "        if where in index[\"deleted\"]:\n            if user not in index[\"held\"]:\n",
     "        if any(where.startswith(x) for x in index[\"deleted\"]):\n            if user not in index[\"held\"]:\n"),
    ("class_deleted_before_self", "use_gate",
     "        if user == decl:\n            hits.add(\"self_only\")\n"
     "        elif where in index[\"deleted\"] and user not in index[\"held\"]:\n            hits.add(\"deleted_module_only\")\n",
     "        if where in index[\"deleted\"] and user not in index[\"held\"]:\n            hits.add(\"deleted_module_only\")\n"
     "        elif user == decl:\n            hits.add(\"self_only\")\n"),
    ("fixed_point_single_pass", "use_gate",
     "        if not new:\n            break\n        held |= new\n",
     "        held |= new\n        break\n"),
    ("r1_rule_deleted_users_gone", "use_gate",
     "            if user not in index[\"held\"]:\n                continue\n",
     "            continue\n"),
    ("first_deleted_only", "use_gate",
     "\"deleted\": frozenset(deleted),",
     "\"deleted\": frozenset(deleted[:1]),"),
    ("class_ignores_held", "use_gate",
     "        elif where in index[\"deleted\"] and user not in index[\"held\"]:\n",
     "        elif where in index[\"deleted\"]:\n"),
    ("unsafe_uses_empty", "use_gate",
     "    removed = set(r[\"decl\"] for r in rows if r[\"arm_b\"] == DELETABLE)\n",
     "    return []\n"),
    ("gate_ignores_unsafe", "use_gate",
     "    ok = not diffs and not unsafe\n",
     "    ok = not diffs\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED-behaviour\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED-behaviour\"\n"),
    ("a_reads_same_module", "use_gate",
     "        if index[\"module_of\"][user] != home:\n",
     "        if True:\n"),
    ("a_skips_deleted_users", "use_gate",
     "        if index[\"module_of\"][user] != home:\n",
     "        if index[\"module_of\"][user] != home and index[\"module_of\"][user] not in index[\"deleted\"]:\n"),
    ("roots_ignored", "use_gate",
     "    return decl in index[\"roots\"]\n",
     "    return False\n"),
    ("class_order_swap", "use_gate",
     "CLASS_ORDER = (\"root\", \"cross_module_use\", \"same_module_use\", ",
     "CLASS_ORDER = (\"root\", \"same_module_use\", \"cross_module_use\", "),
    ("self_class_beats_deleted", "use_gate",
     "\"deleted_module_only\", \"self_only\", \"unused\")\n",
     "\"self_only\", \"deleted_module_only\", \"unused\")\n"),
    ("gate_exit_on_mismatch", "use_gate",
     "    return text, (0 if ok else 1)\n",
     "    return text, 0\n"),
    ("gate_same_ids_off", "use_gate",
     "    for key in sorted(set(declared) | set(observed)):\n",
     "    for key in sorted(set(declared) & set(observed)):\n"),
    ("gate_ignores_class", "use_gate",
     "        elif observed[key] != declared[key]:\n",
     "        elif observed[key][1:] != declared[key][1:]:\n"),
    ("deny_exit_one", "use_gate",
     "        sys.stderr.write(\"DENY %s: %s\\n\" % (exc.code, detail))\n        return 2\n",
     "        sys.stderr.write(\"DENY %s: %s\\n\" % (exc.code, detail))\n        return 1\n"),
    ("on_expiry_unchecked", "use_gate",
     "    if ON_EXPIRY not in ON_EXPIRY_ACCEPTED:\n",
     "    if False:\n"),
    ("unknown_decl_ignored", "use_gate",
     "    if ref not in module_of:\n",
     "    if False:\n"),
    ("deleted_unknown_module_passes", "use_gate",
     "        if name not in module_names:\n",
     "        if False:\n"),
    ("root_in_deleted_passes", "use_gate",
     "        if module_of[ref] in deleted:\n",
     "        if False:\n"),
    ("pin_check_off", "use_gate",
     "        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:\n",
     "        if len(data) != size:\n"),
    ("size_cap_off", "use_gate",
     "    if len(data) > MAX_FILE_BYTES:\n",
     "    if len(data) > MAX_FILE_BYTES + 1:\n"),
    ("depth_cap_off", "use_gate",
     "            if depth > MAX_JSON_DEPTH:\n",
     "            if depth > MAX_JSON_DEPTH + 1:\n"),
    ("use_cap_off", "use_gate",
     "    if len(uses_in) > MAX_USES:\n",
     "    if len(uses_in) > MAX_USES + 1:\n"),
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
    import test_use_gate
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_use_gate, target, None) is not mod:
    sys.exit(97)
print("LOAD-MARKER " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_use_gate))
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
    if ("LOAD-MARKER %s" % name) not in lines:
        return "CRASH"
    try:
        data = json.loads(lines[-1])
    except (ValueError, IndexError):
        return "CRASH"
    if not isinstance(data, dict):
        return "CRASH"
    failures, errors = data.get("failures", 0), data.get("errors", 0)
    if not isinstance(failures, int) or not isinstance(errors, int):
        return "CRASH"
    if failures > 0:
        return "KILLED-behaviour"
    if errors > 0:
        return "CRASH"
    return "SURVIVED"


def run_source(source, target, name, timeout=None):
    """Run one in-memory source for `target` through the child test runner."""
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
    sources = {}
    for target in ("use_gate", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["use_gate"], "use_gate", "baseline", TIMEOUT["seconds"])
    if classify(rc, stdout, timed_out, "baseline") != "SURVIVED":
        sys.stderr.write("DENY baseline: unmutated suite does not pass (on_expiry=%s)\n" % TIMEOUT["on_expiry"])
        return 2
    print("%-17s %-29s %-8s %s" % ("SURVIVED", "control", "unmutated", "load-marker:yes"))
    verdicts = []
    for name, target, old, new in MUTANTS:
        if sources[target].count(old) != 1:
            sys.stderr.write("DENY fragment: mutant %s fragment is not unique in %s.py\n" % (name, target))
            return 2
        rc, stdout, timed_out = run_source(sources[target].replace(old, new), target, name, TIMEOUT["seconds"])
        verdict = classify(rc, stdout, timed_out, name)
        verdicts.append(verdict)
        marker = "load-marker:yes" if ("LOAD-MARKER %s" % name) in stdout.splitlines() else "load-marker:no"
        if timed_out:
            detail = "timeout %ds, on_expiry %s" % (TIMEOUT["seconds"], TIMEOUT["on_expiry"])
        else:
            detail = stdout.strip().splitlines()[-1] if stdout.strip() else "rc %s" % rc
        tag = "required" if name in REQUIRED else "extra"
        print("%-17s %-29s %-8s %s %s" % (verdict, name, tag, marker, detail))
    counts = tally(verdicts)
    print("killed-behaviour %d / crash %d / timeout %d / survived %d (of %d; required %d)" % (
        counts["KILLED-behaviour"], counts["CRASH"], counts["TIMEOUT"], counts["SURVIVED"],
        len(MUTANTS), len(REQUIRED)))
    return 0 if counts["KILLED-behaviour"] == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
