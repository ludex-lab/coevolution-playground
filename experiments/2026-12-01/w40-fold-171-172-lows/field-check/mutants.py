"""Targeted mutants, applied in memory only; no file on disk is edited.

w40 fold adds m_casefold_field and three `.get` mutants (#172 L1) and the
arm C mutants c_* plus the arm C gate mutants (#172 L2).

Each mutated source replaces one module (release_gate or this runner) inside a
child `python3 -B` that runs test_release_gate. The child prints a load marker
`LOAD-MARKER <mutant>` only after the mutated module is the one the tests
import. Verdicts, counted separately: KILLED-behaviour (a test assertion
failed), CRASH (load failure, missing load marker, or test errors only; not a
kill), TIMEOUT (on_expiry DENY; not a kill), SURVIVED. The runner first
confirms the unmutated suite passes and exits 2 otherwise. Exit 0 only when
every mutant is KILLED-behaviour. A crash or timeout is never a kill.
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
LOAD_FAILED = 97

REQUIRED = ("b_single_field_only", "k_off_by_one", "a_checks_composition",
            "unknown_field_passes", "malformed_passes", "table_compare_counts_only",
            "pin_check_off", "timeout_counts_as_kill", "crash_counts_as_kill",
            "m_casefold_field", "m_count_get", "m_group_size_get", "m_group_values_get",
            "c_ignores_homogeneity", "c_whole_population", "c_skips_k", "c_l_is_one",
            "gate_ignores_arm_c", "declared_arm_c_unchecked")

MUTANTS = [
    ("b_single_field_only", "release_gate",
     "    count = view.count_matching(target, names)\n",
     "    count = min([view.count_matching(target, [n]) for n in names] or [view.size()])\n"),
    ("k_off_by_one", "release_gate",
     "    if count < k:\n",
     "    if count <= k:\n"),
    ("a_checks_composition", "release_gate",
     "    return \"PASS\", \"ok\"  # arm A: no single field is forbidden\n",
     "    return arm_b(claim, policy, view, k)\n"),
    ("unknown_field_passes", "release_gate",
     "            if name not in policy:\n",
     "            if False:\n"),
    ("malformed_passes", "release_gate",
     "            raise Deny(\"bad_type\", \"claim %s fields is not a list\" % cid)\n",
     "            fields = []\n"),
    ("table_compare_counts_only", "release_gate",
     "    \"\"\"Row-by-row, four-column compare over the union of claim ids.\"\"\"\n",
     "    return [] if pass_counts(observed) == pass_counts(declared) else [\"pass counts differ\"]\n"),
    ("pin_check_off", "release_gate",
     "        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:\n",
     "        if len(data) != size:\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED-behaviour\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED-behaviour\"\n"),
    ("m_casefold_field", "release_gate",
     "            if name not in policy:\n",
     "            if name.lower().strip() not in policy:\n"),
    ("m_count_get", "release_gate",
     "                   if all(p[n] == target[n] for n in names))\n",
     "                   if all(p.get(n) == target.get(n) for n in names))\n"),
    ("m_group_size_get", "release_gate",
     "    groups = collections.Counter(tuple(p[n] for n in names) for p in people.values())\n"
     "    return groups[tuple(people[claim[\"subject\"]][n] for n in names)]\n",
     "    groups = collections.Counter(tuple(p.get(n) for n in names) for p in people.values())\n"
     "    return groups[tuple(people[claim[\"subject\"]].get(n) for n in names)]\n"),
    ("m_group_values_get", "release_gate",
     "        group = [p for p in self._people.values() if all(p[n] == target[n] for n in names)]\n",
     "        group = [p for p in self._people.values() if all(p.get(n) == target.get(n) for n in names)]\n"),
    ("c_ignores_homogeneity", "release_gate",
     "    if len(set(values)) < L_DIVERSITY:\n",
     "    if False:\n"),
    ("c_whole_population", "release_gate",
     "    values = view.group_values(target, names, SENSITIVE)\n",
     "    values = view.group_values(target, [], SENSITIVE)\n"),
    ("c_skips_k", "release_gate",
     "    if len(values) < k:\n",
     "    if False:\n"),
    ("c_l_is_one", "release_gate",
     "L_DIVERSITY = 2\n",
     "L_DIVERSITY = 1\n"),
    ("gate_ignores_arm_c", "release_gate",
     "        elif observed[cid] != declared[cid]:\n",
     "        elif observed[cid][:3] != declared[cid][:3]:\n"),
    ("declared_arm_c_unchecked", "release_gate",
     "        if not isinstance(c, str) or c not in VERDICTS:\n",
     "        if False:\n"),
    ("c_sensitive_check_off", "release_gate",
     "    if policy.get(SENSITIVE) != \"forbidden\":\n",
     "    if False:\n"),
    ("b_no_composition", "release_gate",
     "    if count < k:\n",
     "    if False:\n"),
    ("k_off_by_one_low", "release_gate",
     "    if count < k:\n",
     "    if count < k - 1:\n"),
    ("b_forbidden_check_off", "release_gate",
     "        if policy.get(name) == \"forbidden\":  # arm B: a forbidden field\n",
     "        if False:\n"),
    ("gate_ignores_class", "release_gate",
     "        elif observed[cid] != declared[cid]:\n",
     "        elif observed[cid][:2] != declared[cid][:2]:\n"),
    ("gate_same_ids_off", "release_gate",
     "    for cid in sorted(set(declared) | set(observed)):\n",
     "    for cid in sorted(set(declared) & set(observed)):\n"),
    ("duplicate_field_off", "release_gate",
     "        if len(set(fields)) != len(fields):\n",
     "        if False:\n"),
    ("k_lower_bound_off", "release_gate",
     "    if k < MIN_K or k > len(people):\n",
     "    if k > len(people):\n"),
    ("k_bool_check_off", "release_gate",
     "    if isinstance(k, bool) or not isinstance(k, int):\n",
     "    if not isinstance(k, int):\n"),
    ("bom_check_off", "release_gate",
     "    if data.startswith(b\"\\xef\\xbb\\xbf\"):\n",
     "    if False:\n"),
    ("cr_check_off", "release_gate",
     "    if b\"\\r\" in data:\n",
     "    if False:\n"),
    ("depth_cap_off", "release_gate",
     "            if depth > MAX_JSON_DEPTH:\n",
     "            if depth > MAX_JSON_DEPTH + 1:\n"),
    ("claim_cap_off", "release_gate",
     "    if len(items) > MAX_CLAIMS:\n        raise Deny(\"too_many\", \"more than %d claims\" % MAX_CLAIMS)\n",
     "    if len(items) > MAX_CLAIMS + 1:\n        raise Deny(\"too_many\", \"more than %d claims\" % MAX_CLAIMS)\n"),
    ("people_cap_off", "release_gate",
     "    if len(items) > MAX_PEOPLE:\n",
     "    if len(items) > MAX_PEOPLE + 1:\n"),
    ("size_cap_off", "release_gate",
     "    if len(data) > MAX_FILE_BYTES:\n",
     "    if len(data) > MAX_FILE_BYTES + 1:\n"),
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
    import test_release_gate
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_release_gate, target, None) is not mod:
    sys.exit(97)
print("LOAD-MARKER " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_release_gate))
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
    if isinstance(failures, bool) or isinstance(errors, bool):
        return "CRASH"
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
    for target in ("release_gate", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["release_gate"], "release_gate", "baseline", TIMEOUT["seconds"])
    if classify(rc, stdout, timed_out, "baseline") != "SURVIVED":
        sys.stderr.write("DENY baseline: unmutated suite does not pass (on_expiry=%s)\n" % TIMEOUT["on_expiry"])
        return 2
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
        print("%-17s %-26s %-8s %s %s" % (verdict, name, tag, marker, detail))
    counts = tally(verdicts)
    print("killed-behaviour %d / crash %d / timeout %d / survived %d (of %d; required %d)" % (
        counts["KILLED-behaviour"], counts["CRASH"], counts["TIMEOUT"], counts["SURVIVED"],
        len(MUTANTS), len(REQUIRED)))
    return 0 if counts["KILLED-behaviour"] == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
