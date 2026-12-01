"""Targeted mutants, applied in memory only; no file on disk is edited.

w40 fold adds a_silent_peek, a_silent_peek_get (#171 L1), b_intersection_only,
classify_split_only and classify_split_inverted (#171 I1).

Each mutated source replaces one module (cert_gate or this runner) inside a
child `python3 -B` that runs test_cert_gate. The child prints a load marker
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

REQUIRED = ("a_reads_world_after", "b_ignores_new_obstacle", "b_fails_on_any_change",
            "table_compare_counts_only", "gate_ignores_class", "empty_world_after_passes",
            "issue_check_off", "unknown_cell_passes", "pin_check_off",
            "timeout_counts_as_kill", "crash_counts_as_kill",
            "a_silent_peek", "a_silent_peek_get", "b_intersection_only", "classify_split_only")

MUTANTS = [
    ("a_reads_world_after", "cert_gate",
     "    view.get(cert[\"issued_against\"])\n",
     "    view.get(case[\"world_after\"])\n"),
    ("b_ignores_new_obstacle", "cert_gate",
     "    inside = safe & after[\"unsafe\"]\n",
     "    inside = set()\n"),
    ("b_fails_on_any_change", "cert_gate",
     "    inside = safe & after[\"unsafe\"]\n",
     "    inside = after[\"unsafe\"] ^ issued[\"unsafe\"]\n"),
    ("table_compare_counts_only", "cert_gate",
     "    \"\"\"Row-by-row, three-column compare over the union of case ids.\"\"\"\n",
     "    return [] if pass_counts(observed) == pass_counts(declared) else [\"pass counts differ\"]\n"),
    ("gate_ignores_class", "cert_gate",
     "        elif observed[cid] != declared[cid]:\n",
     "        elif observed[cid][:2] != declared[cid][:2]:\n"),
    ("empty_world_after_passes", "cert_gate",
     "        if not worlds[after][\"unsafe\"]:\n",
     "        if False:\n"),
    ("issue_check_off", "cert_gate",
     "        if safe & worlds[issued][\"unsafe\"]:\n",
     "        if False:\n"),
    ("unknown_cell_passes", "cert_gate",
     "        if c not in cells:\n",
     "        if False:\n"),
    ("pin_check_off", "cert_gate",
     "        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:\n",
     "        if len(data) != size:\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED-behaviour\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED-behaviour\"\n"),
    ("missing_world_after_defaults", "cert_gate",
     "            raise Deny(\"missing_world_after\", \"case %s names no world_after\" % cid)\n",
     "            after = item[\"world_after\"] = item[\"cert\"][\"issued_against\"]\n"),
    ("gate_same_ids_off", "cert_gate",
     "    for cid in sorted(set(declared) | set(observed)):\n",
     "    for cid in sorted(set(declared) & set(observed)):\n"),
    ("world_order_off", "cert_gate",
     "        if not descends(worlds, after, issued):\n",
     "        if False:\n"),
    ("depth_cap_off", "cert_gate",
     "            if depth > MAX_JSON_DEPTH:\n",
     "            if depth > MAX_JSON_DEPTH + 1:\n"),
    ("cell_cap_off", "cert_gate",
     "    if len(cells) > MAX_CELLS:\n",
     "    if len(cells) > MAX_CELLS + 1:\n"),
    ("case_cap_off", "cert_gate",
     "    if len(items) > MAX_CASES:\n        raise Deny(\"too_many\", \"more than %d cases\" % MAX_CASES)\n",
     "    if len(items) > MAX_CASES + 1:\n        raise Deny(\"too_many\", \"more than %d cases\" % MAX_CASES)\n"),
    ("a_silent_peek", "cert_gate",
     "    view.get(cert[\"issued_against\"])\n    return",
     "    view.get(cert[\"issued_against\"])\n    _peek = view._worlds[case[\"world_after\"]]\n    return"),
    ("a_silent_peek_get", "cert_gate",
     "    view.get(cert[\"issued_against\"])\n    return",
     "    view.get(cert[\"issued_against\"])\n    _peek = view._worlds.get(case[\"world_after\"])\n    return"),
    ("b_intersection_only", "cert_gate",
     "    inside = safe & after[\"unsafe\"]\n",
     "    inside = safe & issued[\"unsafe\"]\n"),
    ("classify_split_only", "cert_gate",
     "    if new_risk_inside(case, worlds):\n",
     "    if set(cert[\"safe\"]) & worlds[cert[\"issued_against\"]][\"unsafe\"]:\n"),
    ("classify_split_inverted", "cert_gate",
     "    if new_risk_inside(case, worlds):\n",
     "    if not new_risk_inside(case, worlds):\n"),
    ("size_cap_off", "cert_gate",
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
    import test_cert_gate
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_cert_gate, target, None) is not mod:
    sys.exit(97)
print("LOAD-MARKER " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_cert_gate))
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
    for target in ("cert_gate", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["cert_gate"], "cert_gate", "baseline", TIMEOUT["seconds"])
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
        print("%-17s %-29s %-8s %s %s" % (verdict, name, tag, marker, detail))
    counts = tally(verdicts)
    print("killed-behaviour %d / crash %d / timeout %d / survived %d (of %d; required %d)" % (
        counts["KILLED-behaviour"], counts["CRASH"], counts["TIMEOUT"], counts["SURVIVED"],
        len(MUTANTS), len(REQUIRED)))
    return 0 if counts["KILLED-behaviour"] == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
