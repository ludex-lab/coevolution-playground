"""Run the preregistered experiment on the fixed run seed.

Usage: python3 -I -B run_experiment.py OUT_DIR
Writes OUT_DIR/results.json and OUT_DIR/results.out. Refuses to overwrite existing results.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import hashlib
import json
import os

from evaluate import CUTOFFS, hypotheses, metrics
from gen_records import N_PER_STRATUM, STRATA, generate

RUN_SEED_SOURCE = 'int(sha256("mb-2026-12-23/check-then-abstain-not-repair")[:8], 16)'
RUN_SEED = int(hashlib.sha256(b"mb-2026-12-23/check-then-abstain-not-repair").hexdigest()[:8], 16)

RATE_KEYS = (
    "fabrication_rate_flagged",
    "fabrication_rate_emitted",
    "silent_error_rate_overall",
    "silent_error_rate_scope",
    "correct_recovery_rate_flagged_extraction_error",
    "correct_recovery_rate_flagged",
    "abstention_rate",
    "coverage",
    "truth_accuracy_on_emitted",
)


def compute():
    records = generate(RUN_SEED)
    m = metrics(records)
    counts = {s: sum(1 for r in records if r["stratum"] == s) for s in STRATA}
    notes = {}
    for r in records:
        if r["stratum"] == "extraction_error":
            kind = r["note"].split("_")[-1]
            if kind not in ("occluded", "ambiguous", "distractor"):
                kind = "clear"
            notes[kind] = notes.get(kind, 0) + 1
    return {
        "run_seed": RUN_SEED,
        "run_seed_source": RUN_SEED_SOURCE,
        "n_per_stratum": N_PER_STRATUM,
        "stratum_counts": counts,
        "extraction_error_text_kinds": dict(sorted(notes.items())),
        "cutoffs": dict(CUTOFFS),
        "metrics": m,
        "hypotheses": hypotheses(m),
    }


def _cell(x):
    if x["rate"] is None:
        return "%d/%d = n/a" % (x["num"], x["den"])
    return "%d/%d = %.4f" % (x["num"], x["den"], x["rate"])


def render(res):
    lines = []
    lines.append("run seed: %d (%s)" % (res["run_seed"], res["run_seed_source"]))
    lines.append("records: %d (%s)" % (
        sum(res["stratum_counts"].values()),
        ", ".join("%s=%d" % (s, res["stratum_counts"][s]) for s in STRATA)))
    lines.append("extraction_error source_text kinds: %s" % ", ".join(
        "%s=%d" % (k, v) for k, v in res["extraction_error_text_kinds"].items()))
    lines.append("")
    for key in RATE_KEYS:
        lines.append("%s:" % key)
        for name in ("forced_repair", "abstain", "provenance_gate"):
            lines.append("  %-16s %s" % (name, _cell(res["metrics"][name][key])))
    lines.append("")
    pg = res["metrics"]["provenance_gate"]["truth_accuracy_on_emitted"]["rate"]
    ab = res["metrics"]["abstain"]["truth_accuracy_on_emitted"]["rate"]
    lines.append("provenance_gate minus abstain, truth_accuracy_on_emitted: %.4f" % (pg - ab))
    lines.append("")
    for k in sorted(res["hypotheses"]):
        lines.append("%s %s" % (k, res["hypotheses"][k]))
    return "\n".join(lines) + "\n"


def main(argv):
    if len(argv) != 2:
        print("usage: run_experiment.py OUT_DIR")
        return 2
    out = argv[1]
    os.makedirs(out, exist_ok=True)
    pj = os.path.join(out, "results.json")
    po = os.path.join(out, "results.out")
    if os.path.exists(pj) or os.path.exists(po):
        print("refusing to overwrite existing results")
        return 3
    res = compute()
    with open(pj, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2, sort_keys=True)
        fh.write("\n")
    text = render(res)
    with open(po, "w", encoding="utf-8") as fh:
        fh.write(text)
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
