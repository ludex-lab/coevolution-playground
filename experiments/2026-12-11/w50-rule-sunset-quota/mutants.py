#!/usr/bin/env python3
"""mutants: seeded faults in rulebook_gate.py, each of which must be killed.

Each mutant replaces one exact source snippet (it must occur exactly once,
else RUNNER_ERROR). The mutated gate is written to a scratch directory and
probed by mutant_probe.py in a child process with a 120 s limit.
Outcomes: KILLED (probe finished and saw >= 1 mismatch), SURVIVED (probe
finished, 0 mismatches), CRASH (no PROBE_DONE line), TIMEOUT, RUNNER_ERROR.
Only KILLED counts as a kill. The unmutated control must SURVIVE.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
GATE = os.path.join(HERE, "rulebook_gate.py")
PROBE = os.path.join(HERE, "mutant_probe.py")
LIMIT_S = 120

MUTANTS = (
    ("sunset_strict_lt", 'return d - rule["last"] <= sunset', 'return d - rule["last"] < sunset'),
    ("quota_off_by_one", "if owned[a] > quota:", "if owned[a] >= quota:"),
    ("cap_off_by_one", "if len(live_ids) > cap:", "if len(live_ids) >= cap:"),
    ("renew_revives_zombie", '                if ok:\n                    rule["last"] = d',
     '                if True:\n                    rule["last"] = d'),
    ("retired_treated_as_live", '        if rule["retired"] is not None and rule["retired"] <= d:\n            return False\n        return d',
     '        if rule["retired"] is not None and rule["retired"] < -1:\n            return False\n        return d'),
    ("spike_window_off_by_one", 'lo = d - case["window_days"] + 1', 'lo = d - case["window_days"]'),
    ("on_zombie_fallback", 'add(e, "zombie_rule", case["on_zombie"],', 'add(e, "zombie_rule", "HOLD",'),
    ("conflict_ignores_key", 'if r1["scope"] == r2["scope"] and r1["key"] == r2["key"] and',
     'if r1["scope"] == r2["scope"] and'),
    ("same_day_order_bug", 'sorted(events, key=lambda x: (x["day"], x["seq"]))',
     'sorted(events, key=lambda x: (x["day"], -x["seq"]))'),
    ("budget_summed_across_days", "bkey = (agent, d)", "bkey = (agent, 0)"),
    ("oversize_limit_is_inclusive", "if len(data) > CAP_BYTES:", "if len(data) >= CAP_BYTES:"),
    ("deep_nesting_uncaught", "except (ValueError, RecursionError, OverflowError):", "except (ValueError, OverflowError):"),
    ("one_line_escape_removed", "    esc_out = []\n    for ch in s:", "    return s\n    esc_out = []\n    for ch in s:"),
    ("unmeasured_treated_as_zero_cost", 'spent = e.get("actions_spent")', 'spent = e.get("actions_spent", 0)'),
    ("not_owner_unchecked", 'if op in ("renew", "retire") and owners[rid] != agent:',
     'if op in ("renew",) and owners[rid] != agent and False:'),
    ("same_set_value_clashes", "return a.startswith(\"set:\") and b.startswith(\"set:\") and a != b",
     "return a.startswith(\"set:\") and b.startswith(\"set:\")"),
    ("duplicate_json_key_merged", "object_pairs_hook=_pairs_hook,", "object_pairs_hook=dict,"),
)

KILL_LINE = re.compile(r"^PROBE_DONE mismatches=(\d+)$", re.M)


def classify(stdout_text):
    m = KILL_LINE.search(stdout_text)
    if not m:
        return "CRASH", None
    n = int(m.group(1))
    return ("KILLED" if n > 0 else "SURVIVED"), n


def run_one(name, old, new, source=None, limit_s=LIMIT_S):
    if source is None:
        with open(GATE, encoding="utf-8") as fh:
            source = fh.read()
    if old is not None:
        if source.count(old) != 1:
            return "RUNNER_ERROR", None
        source = source.replace(old, new)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "rulebook_gate.py")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(source)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        try:
            p = subprocess.run([sys.executable, "-B", PROBE, path], capture_output=True,
                               timeout=limit_s, env=env, cwd=tmp)
        except subprocess.TimeoutExpired:
            return "TIMEOUT", None
    if p.returncode != 0:
        return "CRASH", None
    return classify(p.stdout.decode("utf-8", "replace"))


def main():
    counts = {"KILLED": 0, "SURVIVED": 0, "CRASH": 0, "TIMEOUT": 0, "RUNNER_ERROR": 0}
    for name, old, new in MUTANTS:
        outcome, n = run_one(name, old, new)
        counts[outcome] += 1
        print("mutant %-32s %s%s" % (name, outcome, "" if n is None else " (mismatches=%d)" % n))
    control, n = run_one("control", None, None)
    print("mutant %-32s %s%s" % ("control (unmutated)", control, "" if n is None else " (mismatches=%d)" % n))
    total = len(MUTANTS)
    print("mutants: %d total, killed=%d, survived=%d, crash=%d, timeout=%d, runner_error=%d; control %s"
          % (total, counts["KILLED"], counts["SURVIVED"], counts["CRASH"], counts["TIMEOUT"],
             counts["RUNNER_ERROR"], control))
    good = counts["KILLED"] == total and total >= 14 and control == "SURVIVED"
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
