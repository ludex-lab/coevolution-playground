"""Mutation suite for w52-cot-evidence-licensor. Run: python3 -B mutants.py

Each mutant is one exact text change to licensor.py (the old text must occur
exactly once). The probe (mutation_probe.py) runs against the mutated copy in a
scratch folder. Outcomes: KILLED, SURVIVED, CRASH, TIMEOUT, RUNNER_ERROR.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SUPPORT = ("oracle.py", "fixtures.py", "corpus.py")

MUTANTS = [
    ("missing_mapped_item_ignored", 'links.append((item, None, "unsupported"))', "pass"),
    ("unmapped_property_computes_licensed", 'label = "not_licensed" if unmapped else license_label(',
     "label = license_label("),
    ("evidence_findings_only_referenced", "for e in doc[\"evidence\"]:\n        findings.extend(evidence_findings(e))",
     "for e in [by_id[r] for c in doc[\"conclusions\"] for r in c[\"requires\"]]:\n"
     "        findings.extend(evidence_findings(e))"),
    ("monitor_kind_requirement_dropped", '"artifact->monitor": ("monitor_accuracy",),', '"artifact->monitor": (),'),
    ("isinstance_for_int", "if type(v) is not int:", "if not isinstance(v, int):"),
    ("value_error_unmapped", "except (ValueError, RecursionError, OverflowError, MemoryError)",
     "except (RecursionError, OverflowError, MemoryError)"),
    ("output_escaper_removed", "def esc(text):\n", "def esc(text):\n    return text\n"),
    ("unsupported_printed_absent", '"unsupported": "not shown"', '"unsupported": "absent"'),
    ("finding_sort_key_removed", "ordered = sorted(set(findings), key=finding_key)",
     "ordered = list(dict.fromkeys(findings))"),
    ("tier_match_check_removed", "    return entry[\"tier\"] == conclusion_tier", "    return True"),
    ("depth_scan_ignores_strings", "        if in_str:\n", "        if in_str and False:\n"),
    ("assumed_beats_unsupported",
     '    if "unsupported" in statuses:\n        return "not_licensed"\n    if "assumed" in statuses:\n'
     '        return "conditionally_licensed"\n',
     '    if "assumed" in statuses:\n        return "conditionally_licensed"\n    if "unsupported" in statuses:\n'
     '        return "not_licensed"\n'),
    ("baseline_tie_counts_as_above", 'return m["correct"] > m["baseline_correct"]',
     'return m["correct"] >= m["baseline_correct"]'),
    ("bom_stripped_not_rejected",
     '        raise Deny("bom_rejected", "a UTF-8 byte order mark is rejected, not stripped")',
     "        raw = raw[3:]"),
    ("int_accepted_as_bool", "if type(v) is not bool:", "if v not in (True, False):"),
    ("depth_cap_off_by_one", "MAX_DEPTH = 6", "MAX_DEPTH = 7"),
    ("size_cap_off_by_one", "if len(raw) > MAX_BYTES:", "if len(raw) >= MAX_BYTES:"),
    ("hold_reason_line_dropped", "            if not explained:", "            if False:"),
    ("duplicate_requires_unchecked", "        if ref in listed:", "        if False:"),
    ("relative_tier_finding_dropped", '                findings.append(("tier_mismatch", cid + ":" + rid))',
     "                pass"),
]


def mutate(source, old, new):
    if source.count(old) != 1:
        return None
    return source.replace(old, new)


def run_one(source, probe="mutation_probe.py", timeout=120):
    """Run the probe against one licensor source text; return an outcome word."""
    if source is None or not os.path.isfile(os.path.join(HERE, probe)):
        return "RUNNER_ERROR"
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "licensor.py"), "w", encoding="utf-8") as handle:
            handle.write(source)
        for name in SUPPORT + (probe,):
            shutil.copyfile(os.path.join(HERE, name), os.path.join(tmp, name))
        try:
            proc = subprocess.run([sys.executable, "-B", probe], cwd=tmp, capture_output=True, timeout=timeout,
                                  env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        except subprocess.TimeoutExpired:
            return "TIMEOUT"
    tail = proc.stdout.decode("ascii", "replace").strip().splitlines()[-1:] or [""]
    if proc.returncode == 0 and tail[0] == "probe:green":
        return "SURVIVED"
    if proc.returncode == 1 and tail[0] == "probe:red":
        return "KILLED"
    return "CRASH"


def run_suite():
    with open(os.path.join(HERE, "licensor.py"), encoding="utf-8") as handle:
        source = handle.read()
    jobs = [("control_unmutated", source)] + [(name, mutate(source, old, new)) for name, old, new in MUTANTS]
    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(lambda job: run_one(job[1]), jobs))
    return list(zip([name for name, _ in jobs], outcomes))


def main():
    results = run_suite()
    lines = ["%-40s %s" % (name, outcome) for name, outcome in results]
    control = results[0][1]
    killed = sum(1 for _, o in results[1:] if o == "KILLED")
    bad = sum(1 for _, o in results[1:] if o in ("CRASH", "TIMEOUT", "RUNNER_ERROR"))
    lines.append("mutants killed %d/%d; control %s; crash/timeout/runner_error %d" % (
        killed, len(results) - 1, control, bad))
    green = control == "SURVIVED" and killed == len(results) - 1 and len(results) - 1 >= 14
    sys.stdout.write("\n".join(lines) + "\n")
    return 0 if green else 1


if __name__ == "__main__":
    sys.exit(main())
