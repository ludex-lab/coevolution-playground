"""Behaviour mutants, applied in memory only; no file on disk is edited.

Each mutated source replaces one module (kono or this runner) inside a fresh
child `python3 -B` that runs test_kono. The child prints `PROBE_LOADED <mutant>`
only after it has confirmed that the mutated module is the one the tests
import. Verdicts, counted separately: KILLED-behaviour (a test assertion
failed), CRASH (load failure, missing probe, or test errors only; not a
kill), TIMEOUT (on_expiry DENY; not a kill), SURVIVED. The unmutated control
must survive, else exit 2. Exit 0 only when every mutant is KILLED-behaviour.
A crash or a timeout is never a kill.
"""

import json
import os
import subprocess
import sys

import kono

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = {"seconds": 300, "on_expiry": "DENY"}
LOAD_FAILED = 97

REQUIRED = ("capture_over_opponent", "capture_onto_empty", "capture_mandatory", "white_moves_first",
            "diagonal_lines", "cap_counts_as_win", "blocked_side_wins", "timeout_plays_a_move")

K = "kono"
MUTANTS = [
    # draughts jump (over an opponent onto an empty point) treated as legal
    ("capture_over_opponent", K,
     "        return \"jump_over_opponent\"\n",
     "        return None if landing == EMPTY else \"jump_over_opponent\"\n"),
    ("capture_onto_empty", K,
     "    if landing != other:\n",
     "    if landing == side:\n"),
    ("capture_mandatory", K,
     "    moves.sort(key=move_key)\n    return moves\n",
     "    moves.sort(key=move_key)\n    jumps = [m for m in moves if m[0] == \"jump\"]\n"
     "    return jumps if jumps else moves\n"),
    ("white_moves_first", K,
     "FIRST = BLACK\n",
     "FIRST = WHITE\n"),
    ("diagonal_lines", K,
     "DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))\n",
     "DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))\n"),
    ("cap_counts_as_win", K,
     "            result, reason = HOLD, \"cap_reached\"\n",
     "            result, reason = WINS[BLACK if count(board, BLACK) >= count(board, WHITE) else WHITE], "
     "\"cap_reached\"\n"),
    ("blocked_side_wins", K,
     "            result, reason = WINS[opponent(side)], \"blocked\"\n",
     "            result, reason = WINS[side], \"blocked\"\n"),
    ("timeout_plays_a_move", K,
     "        if game[\"stall_at_ply\"] == ply + 1:\n",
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
]

CHILD = r"""
import io, json, sys, types, unittest
target, path, name = sys.argv[1], sys.argv[2], sys.argv[3]
src = sys.stdin.read()
try:
    mod = types.ModuleType(target)
    mod.__file__ = path
    sys.modules[target] = mod
    exec(compile(src, target + "_mutant", "exec"), mod.__dict__)
    import test_kono
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_kono, "K" if target == "kono" else "M", None) is not mod:
    sys.exit(97)
print("PROBE_LOADED " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_kono))
print(json.dumps({"failures": len(res.failures), "errors": len(res.errors),
                  "failed": sorted(t.id().split(".", 1)[1] for t, _ in res.failures),
                  "errored": sorted(t.id().split(".", 1)[1] for t, _ in res.errors)}))
"""


def is_killed(verdict):
    return verdict == "KILLED-behaviour"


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
            [sys.executable, "-B", "-c", CHILD, target, os.path.join(HERE, target + ".py"), name],
            input=source, capture_output=True, text=True, cwd=HERE, timeout=timeout,
        )
        return proc.returncode, proc.stdout, False
    except subprocess.TimeoutExpired:
        return None, "", True


def main():
    try:
        cfg = kono.check_timeout(TIMEOUT, "TIMEOUT", kono.RUNNER_ON_EXPIRY)
    except kono.Deny as exc:
        sys.stderr.write("DENY %s: %s\n" % (exc.code, exc.detail))
        return 2
    sources = {}
    for target in ("kono", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["kono"], "kono", "control", cfg["seconds"])
    control = classify(rc, stdout, timed_out, "control")
    if control != "SURVIVED":
        sys.stderr.write("DENY control: the unmutated suite does not pass (%s)\n" % control)
        return 2
    print("%-17s %-24s %-9s %s" % ("SURVIVED", "control", "unmutated", "probe:yes"))
    verdicts, required_killed = [], 0
    for name, target, old, new in MUTANTS:
        if sources[target].count(old) != 1:
            sys.stderr.write("DENY fragment: mutant %s fragment is not unique in %s.py\n" % (name, target))
            return 2
        rc, stdout, timed_out = run_source(sources[target].replace(old, new), target, name, cfg["seconds"])
        verdict = classify(rc, stdout, timed_out, name)
        verdicts.append(verdict)
        if name in REQUIRED and is_killed(verdict):
            required_killed += 1
        lines = stdout.strip().splitlines() if isinstance(stdout, str) else []
        probe = "yes" if ("PROBE_LOADED %s" % name) in lines else "no"
        detail = lines[-1] if lines and verdict != "TIMEOUT" else ""
        print("%-17s %-24s %-9s probe:%s %s" % (
            verdict, name, "required" if name in REQUIRED else "runner", probe, detail))
    counts = {v: verdicts.count(v) for v in ("KILLED-behaviour", "CRASH", "TIMEOUT", "SURVIVED")}
    print("required behaviour mutants killed %d / %d" % (required_killed, len(REQUIRED)))
    print("killed-behaviour %d / crash %d / timeout %d / survived %d (of %d; control survived)" % (
        counts["KILLED-behaviour"], counts["CRASH"], counts["TIMEOUT"], counts["SURVIVED"], len(verdicts)))
    return 0 if all(is_killed(v) for v in verdicts) else 1


if __name__ == "__main__":
    sys.exit(main())
