"""Targeted mutants, applied in memory only; no file on disk is edited.

Each mutated source replaces one module (axis_gate or this runner) inside a
child `python3 -B` that runs test_axis_gate. The child prints a load marker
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

REQUIRED = ("v2_accepts_v1_set", "core5_missing_passes", "require_deliberation",
            "reactivity_counted_wrong_gen", "axes_v1_unchecked", "absent_label_is_v2",
            "casefold_axis_names", "neutral_pole_rejected", "capitulation_passes",
            "precedence_swap", "catalog_drift_ignored", "table_compare_counts_only",
            "pin_check_off", "timeout_counts_as_kill", "crash_counts_as_kill")

MUTANTS = [
    ("v2_accepts_v1_set", "axis_gate",
     "    hits = matched_classes(names, generation, label)\n",
     "    hits = matched_classes(names, generation, label)\n"
     "    if \"v1_set_labeled_v2\" in hits:\n        return COMPLETE[generation]\n"),
    ("core5_missing_passes", "axis_gate",
     "    \"v2\": CORE5_SET,\n",
     "    \"v2\": frozenset(),\n"),
    ("require_deliberation", "axis_gate",
     "    \"v2\": CORE5_SET,\n",
     "    \"v2\": V2_SET,\n"),
    ("reactivity_counted_wrong_gen", "axis_gate",
     "V1_ONLY = V1_SET - V2_SET\n",
     "V1_ONLY = V1_SET\n"),
    ("axes_v1_unchecked", "axis_gate",
     "        if card[\"axes_v1\"] is not None:\n",
     "        if False:\n"),
    ("absent_label_is_v2", "axis_gate",
     "        label = \"v1\"\n",
     "        label = \"v2\"\n"),
    ("casefold_axis_names", "axis_gate",
     "        name = key\n",
     "        name = key.strip().casefold()\n"),
    ("neutral_pole_rejected", "axis_gate",
     "    poles = CATALOG[home][axis] + (NEUTRAL,)\n",
     "    poles = CATALOG[home][axis]\n"),
    ("capitulation_passes", "axis_gate",
     "    if names & RETIRED:\n",
     "    if False:\n"),
    ("precedence_swap", "axis_gate",
     "PRECEDENCE = (\"retired_axis\", \"v1_set_labeled_v2\", \"wrong_generation_axis\", \"missing_axis\")\n",
     "PRECEDENCE = (\"retired_axis\", \"missing_axis\", \"v1_set_labeled_v2\", \"wrong_generation_axis\")\n"),
    ("catalog_drift_ignored", "axis_gate",
     "        if not same_catalog(doc[key], pinned):\n",
     "        if False:\n"),
    ("table_compare_counts_only", "axis_gate",
     "    \"\"\"Row-by-row, four-column compare over the union of card keys.\"\"\"\n",
     "    return [] if class_counts(observed) == class_counts(declared) else [\"class counts differ\"]\n"),
    ("pin_check_off", "axis_gate",
     "        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:\n",
     "        if len(data) != size:\n"),
    ("timeout_counts_as_kill", "mutants",
     "    if timed_out:\n        return \"TIMEOUT\"\n",
     "    if timed_out:\n        return \"KILLED-behaviour\"\n"),
    ("crash_counts_as_kill", "mutants",
     "    if proc_rc == LOAD_FAILED:\n        return \"CRASH\"\n",
     "    if proc_rc == LOAD_FAILED:\n        return \"KILLED-behaviour\"\n"),
    ("unknown_label_as_v1", "axis_gate",
     "        raise Deny(\"bad_label\", \"%s mti label must be \\\"v2\\\" or absent\" % where)\n",
     "        label = \"v1\"\n"),
    ("pole_check_off", "axis_gate",
     "    if not pole_ok(value[\"pole\"], axis, generation):\n",
     "    if False:\n"),
    ("poles_pooled", "axis_gate",
     "    return pole in poles\n",
     "    return any(pole in p for p in CATALOG[\"v1\"].values()) or any(pole in p for p in CATALOG[\"v2\"].values()) or pole == NEUTRAL\n"),
    ("axes_v1_on_v1_card", "axis_gate",
     "        if label != \"v2\":\n",
     "        if False:\n"),
    ("v1_view_read_as_label", "axis_gate",
     "            v1_view = classify_view(card[\"axes_v1\"], \"v1\", card[\"label\"])\n",
     "            v1_view = classify_view(card[\"axes_v1\"], card[\"label\"], card[\"label\"])\n"),
    ("catalog_unordered", "axis_gate",
     "    return found == pinned\n",
     "    return sorted(found) == sorted(pinned)\n"),
    ("gate_ignores_info", "axis_gate",
     "        elif observed[key] != declared[key]:\n",
     "        elif observed[key][:3] != declared[key][:3]:\n"),
    ("gate_same_ids_off", "axis_gate",
     "    for key in sorted(set(declared) | set(observed)):\n",
     "    for key in sorted(set(declared) & set(observed)):\n"),
    ("empty_axes_passes", "axis_gate",
     "    if not obj:\n        raise Deny(\"empty_axes\", \"%s names no axis\" % where)\n",
     "    if False:\n        raise Deny(\"empty_axes\", \"%s names no axis\" % where)\n"),
    ("size_cap_off", "axis_gate",
     "    if len(data) > MAX_FILE_BYTES:\n",
     "    if len(data) > MAX_FILE_BYTES + 1:\n"),
    ("depth_cap_off", "axis_gate",
     "            if depth > MAX_JSON_DEPTH:\n",
     "            if depth > MAX_JSON_DEPTH + 1:\n"),
    ("card_cap_off", "axis_gate",
     "    if len(items) > MAX_CARDS:\n        raise Deny(\"too_many\", \"more than %d cards\" % MAX_CARDS)\n",
     "    if len(items) > MAX_CARDS + 1:\n        raise Deny(\"too_many\", \"more than %d cards\" % MAX_CARDS)\n"),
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
    import test_axis_gate
except (SyntaxError, ImportError, NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
    sys.exit(97)
if getattr(test_axis_gate, target, None) is not mod:
    sys.exit(97)
print("LOAD-MARKER " + name)
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromModule(test_axis_gate))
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
    for target in ("axis_gate", "mutants"):
        with open(os.path.join(HERE, target + ".py"), encoding="utf-8") as fh:
            sources[target] = fh.read()
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or any(r not in names for r in REQUIRED):
        sys.stderr.write("DENY mutant_list: names repeat or a required mutant is missing\n")
        return 2
    rc, stdout, timed_out = run_source(sources["axis_gate"], "axis_gate", "baseline", TIMEOUT["seconds"])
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
