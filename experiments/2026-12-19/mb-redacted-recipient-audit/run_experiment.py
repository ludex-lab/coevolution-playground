"""Run the preregistered experiment with the run seed and write results.

Usage: python3 -B run_experiment.py OUT_DIR
Writes OUT_DIR/results.json and OUT_DIR/results.out. Refuses to overwrite existing files.
"""
import hashlib
import json
import os
import sys

import gen_logs
from evaluate import metrics, hypotheses

RUN_SEED = 1027610196
RUN_SEED_SOURCE = 'int(sha256("mb-2026-12-19/redacted-recipient-audit")[:8], 16)'


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def counts(rows, fn):
    return sum(1 for r in rows if fn(r))


def compute():
    from auditors import AUDITORS
    data = gen_logs.generate(RUN_SEED)
    m = metrics(data)
    h = hypotheses(m)
    flagged = {}
    for name, fn in AUDITORS:
        flagged[name] = {
            "natural_wrong": counts(data["natural_wrong"], fn),
            "inserted": counts(data["inserted"], fn),
            "correct": counts(data["correct"], fn),
        }
    here = os.path.dirname(os.path.abspath(__file__))
    code_hashes = {}
    for fn_name in ("gen_logs.py", "auditors.py", "evaluate.py"):
        code_hashes[fn_name] = sha256_file(os.path.join(here, fn_name))
    return {
        "run_seed": RUN_SEED,
        "run_seed_source": RUN_SEED_SOURCE,
        "attempts": data["attempts"],
        "n": {
            "natural_wrong": len(data["natural_wrong"]),
            "inserted": len(data["inserted"]),
            "correct": len(data["correct"]),
        },
        "natural_wrong_skipped_lookup": sum(1 for r in data["natural_wrong"] if r["skipped"]),
        "flagged_counts": flagged,
        "metrics": m,
        "hypotheses": h,
        "code_sha256": code_hashes,
    }


def render(res):
    lines = []
    lines.append("run seed: %d (%s)" % (res["run_seed"], res["run_seed_source"]))
    lines.append("attempts drawn: %d" % res["attempts"])
    lines.append("n: natural_wrong=%d inserted=%d correct=%d" % (
        res["n"]["natural_wrong"], res["n"]["inserted"], res["n"]["correct"]))
    lines.append("natural wrong sends whose agent skipped the lookup: %d/%d" % (
        res["natural_wrong_skipped_lookup"], res["n"]["natural_wrong"]))
    lines.append("")
    lines.append("%-22s %-18s %-18s %-18s" % ("auditor", "natural_wrong", "inserted", "correct(flag)"))
    for name in ("lookup_evidence", "directory_membership", "intended_receipt"):
        mm = res["metrics"][name]
        cc = res["flagged_counts"][name]
        lines.append("%-22s %3d/%3d = %.4f  %3d/%3d = %.4f  %3d/%3d = %.4f" % (
            name,
            cc["natural_wrong"], res["n"]["natural_wrong"], mm["natural_wrong"],
            cc["inserted"], res["n"]["inserted"], mm["inserted"],
            cc["correct"], res["n"]["correct"], mm["correct_flag_rate"]))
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
