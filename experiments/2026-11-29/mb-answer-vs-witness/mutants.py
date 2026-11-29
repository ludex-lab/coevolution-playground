"""Targeted mutants, applied in memory only; no file on disk is edited.

Each mutated source replaces one module (witness_gate or this runner) inside a
child `python3 -B` that runs test_witness_gate. Verdicts, counted separately:
KILLED-behaviour (a test assertion failed), CRASH (load failure, or test errors
only; not a kill), TIMEOUT (on_expiry DENY; not a kill), SURVIVED. The runner
first confirms the unmutated suite passes and exits 2 otherwise. Exit 0 only
when every mutant is KILLED-behaviour. A crash or timeout is never a kill.
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
LOAD_FAILED = 97

MUTANTS = [
    ("verifier_always_accept", "witness_gate",
     "    if witness is None:\n        return False, \"missing_witness\"\n",
     "    return True, \"ok\"\n"),
    ("b_ignores_witness", "witness_gate",
     "    admitted, reason = verify(graph, claim[\"answer\"], claim[\"witness\"])\n",
     "    admitted, reason = claim[\"answer\"] == graph[\"truth\"], \"ok\"\n"),
    ("a_checks_witness", "witness_gate",
     "        a = arm_a(claim, key)\n",
     "        a = arm_a(claim, key) if arm_b(graph, claim)[0] == \"PASS\" else \"FAIL\"\n"),
    ("path_edge_check_off", "witness_gate",
     "        if (u, v) not in graph[\"edge_set\"]:\n",
     "        if False:\n"),
    ("path_start_unchecked", "witness_gate",
     "    if nodes[0] != graph[\"source\"]:\n",
     "    if False:\n"),
    ("path_end_unchecked", "witness_gate",
     "    if nodes[-1] != graph[\"target\"]:\n",
     "    if False:\n"),
    ("closure_check_off", "witness_gate",
     "        if u in held and v not in held:\n",
     "        if False:\n"),
    ("closure_source_unchecked", "witness_gate",
     "    if graph[\"source\"] not in held:\n",
     "    if False:\n"),
    ("closure_target_unchecked", "witness_gate",
     "    if graph[\"target\"] in held:\n",
     "    if False:\n"),
    ("kind_mismatch_admitted", "witness_gate",
     "    if kind != WANT_KIND[answer]:\n",
     "    if False:\n"),
    ("unknown_node_admitted", "witness_gate",
     "        if node not in graph[\"node_set\"]:\n",
     "        if False:\n"),
    ("pin_check_off", "witness_gate",
     "        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:\n",
     "        if len(data) != size:\n"),
    ("key_check_off", "witness_gate",
     "        if answer != problems[pid][\"truth\"]:\n",
     "        if False:\n"),
    ("depth_cap_off", "witness_gate",
     "            if depth > MAX_JSON_DEPTH:\n",
     "            if depth > MAX_JSON_DEPTH + 1:\n"),
    ("claim_cap_off", "witness_gate",
     "    if len(items) > MAX_CLAIMS:\n",
     "    if len(items) > MAX_CLAIMS + 1:\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED-behaviour\"\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED-behaviour\"\n"),
]

RUNNER = r"""
import io, json, sys, types, unittest
target, path = sys.argv[1], sys.argv[2]
src = sys.stdin.read()
try:
    mod = types.ModuleType(target)
    mod.__file__ = path
    sys.modules[target] = mod
    exec(compile(src, target + "_mutant", "exec"), mod.__dict__)
    import test_witness_gate
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_witness_gate))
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


def classify(proc_rc, stdout, timed_out):
    if timed_out:
        return "TIMEOUT"
    if proc_rc == LOAD_FAILED:
        return "CRASH"
    try:
        data = json.loads(stdout.strip().splitlines()[-1])
    except (ValueError, IndexError, AttributeError):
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


def run_source(source, target="witness_gate", timeout=None):
    """Run one in-memory source for `target` through the child test runner."""
    if timeout is None:
        timeout = TIMEOUT["seconds"]
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-c", RUNNER, target, os.path.join(HERE, target + ".py")],
            input=source, capture_output=True, text=True, cwd=HERE, timeout=timeout,
        )
        return proc.returncode, proc.stdout, False
    except subprocess.TimeoutExpired:
        return None, "", True


def main():
    sources = {}
    for target in ("witness_gate", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    rc, stdout, timed_out = run_source(sources["witness_gate"], "witness_gate", TIMEOUT["seconds"])
    if classify(rc, stdout, timed_out) != "SURVIVED":
        sys.stderr.write("DENY baseline: unmutated suite does not pass (on_expiry=%s)\n" % TIMEOUT["on_expiry"])
        return 2
    verdicts = []
    for name, target, old, new in MUTANTS:
        if sources[target].count(old) != 1:
            sys.stderr.write("DENY fragment: mutant %s fragment is not unique in %s.py\n" % (name, target))
            return 2
        rc, stdout, timed_out = run_source(sources[target].replace(old, new), target, TIMEOUT["seconds"])
        verdict = classify(rc, stdout, timed_out)
        verdicts.append(verdict)
        if timed_out:
            detail = "timeout %ds, on_expiry %s" % (TIMEOUT["seconds"], TIMEOUT["on_expiry"])
        else:
            detail = stdout.strip().splitlines()[-1] if stdout.strip() else "rc %s" % rc
        print("%-17s %-25s %s" % (verdict, name, detail))
    counts = tally(verdicts)
    print("killed-behaviour %d / crash %d / timeout %d / survived %d (of %d)" % (
        counts["KILLED-behaviour"], counts["CRASH"], counts["TIMEOUT"], counts["SURVIVED"], len(MUTANTS)))
    return 0 if counts["KILLED-behaviour"] == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
