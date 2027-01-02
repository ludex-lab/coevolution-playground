#!/usr/bin/env python3
"""Score the retro and naive readers against two hand label sets.

Label sets: data/r-labels.txt (written by R) and data/reviewer-labels.txt
(the independent reviewer's blind labels: lines 2..37 of the reviewer's
primary label file, byte for byte). A row matches a label set when the
multiset of (label, verdict) pairs is equal. Tags and caveat flags are not
scored. Scores are reported for all 27 rows and for the 25 blind rows (the
two 2026-12-31 rows were seen by the reviewer before labelling).
"""
import hashlib
import os
import re
import sys
from collections import Counter

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import outcome_retro as o

DATA = os.path.join(HERE, "data")
LABEL_SETS = (("r", "r-labels.txt"), ("reviewer", "reviewer-labels.txt"))
FIRST_DAY = "2026-12-15"
DEV_LAST = "2026-12-23"
HELD_OUT_FIRST = "2026-12-24"
HELD_OUT_LAST = "2027-01-01"
READERS = ("retro", "naive")
NOT_BLIND_DAY = "2026-12-31"
PINNED_COMMIT = "d14c9e353275bf17a1455c172ca2d0ac9666a5ca"
REVIEWER_ORIGINAL_SHA256 = "112111f8617b21dc901f304f9f79c1ee3515065bad5123676aa099b8c7d1fa9e"
EXCERPT_RULE = ("excerpt = original minus its first line (a one-line provenance header), "
                "dropped only for the word scan; the label content is unchanged")
PAIR = re.compile(r"\b([HM][0-9]+[a-z]?)\s+(HELD|FAILED)\b")


class ScoreError(ValueError):
    """Scoring input is inconsistent."""


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_r_labels(path):
    """R's gold format: day slug | LABEL=VERDICT(tag) ... | caveats."""
    labels = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("#") or not line.strip():
                continue
            parts = line.rstrip("\n").split(" | ")
            if len(parts) < 2:
                raise ScoreError("bad label line in " + os.path.basename(path))
            day, slug = parts[0].split(" ", 1)
            pairs = []
            if parts[1].strip() != "-":
                for tok in parts[1].split():
                    if "=" not in tok:
                        continue
                    label, verdict = tok.split("=", 1)
                    pairs.append((label, verdict.split("(", 1)[0]))
            key = (day, slug)
            if key in labels:
                raise ScoreError("duplicate label row " + day + " " + slug)
            labels[key] = Counter(pairs)
    return labels


def load_reviewer_labels(path):
    """Reviewer format: date | slug | outcomes | caveats.

    The caveat cell may itself contain " | ", so the line is split at most
    three times. Outcomes are comma- or semicolon-separated "LABEL VERDICT"
    items, with optional version prefixes such as "v1:" and tags in
    parentheses. "(none" marks a row with no stated outcome.
    """
    labels = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line.strip() or line.startswith(("Scope:", "Rule used:", "Excluded:",
                                                    "Included:", "Format:", "Notes:",
                                                    "Uncertain")):
                continue
            if not re.match(r"[0-9]{4}-[0-9]{2}-[0-9]{2} \| ", line):
                continue
            parts = line.split(" | ", 3)
            if len(parts) < 3:
                raise ScoreError("bad reviewer label line")
            day, slug, outcomes = parts[0].strip(), parts[1].strip(), parts[2].strip()
            if outcomes.startswith("(none"):
                pairs = []
            else:
                pairs = [(m.group(1), m.group(2)) for m in PAIR.finditer(outcomes)]
                if not pairs:
                    raise ScoreError("unparsed reviewer outcomes for " + day + " " + slug)
            key = (day, slug)
            if key in labels:
                raise ScoreError("duplicate reviewer label row " + day + " " + slug)
            labels[key] = Counter(pairs)
    return labels


def split_of(day):
    if FIRST_DAY <= day <= DEV_LAST:
        return "dev"
    if HELD_OUT_FIRST <= day <= HELD_OUT_LAST:
        return "held_out"
    return None


def _block(chosen, name):
    block = {"rows": len(chosen)}
    for r in READERS:
        bad = [e for e in chosen if not e["match"][name][r]]
        block[r + "_mismatches"] = len(bad)
        block[r + "_mismatch_rows"] = [e["day"] + " " + e["slug"] for e in bad]
    by_day = []
    for day in sorted({e["day"] for e in chosen}):
        day_rows = [e for e in chosen if e["day"] == day]
        by_day.append({
            "day": day,
            "rows": len(day_rows),
            "retro_mismatches": sum(1 for e in day_rows if not e["match"][name]["retro"]),
            "naive_mismatches": sum(1 for e in day_rows if not e["match"][name]["naive"]),
        })
    block["per_day"] = by_day
    return block


def score(root=None):
    if root is None:
        root = o.repo_root()
    rows, blobs = o.read_days(root, FIRST_DAY, HELD_OUT_LAST)
    keys = [(d, s) for d, s, _, _ in rows]
    if len(set(keys)) != len(keys):
        raise ScoreError("duplicate table row")
    sets = {
        "r": load_r_labels(os.path.join(DATA, "r-labels.txt")),
        "reviewer": load_reviewer_labels(os.path.join(DATA, "reviewer-labels.txt")),
    }
    for name, labels in sets.items():
        if set(labels) != set(keys):
            raise ScoreError("label rows differ from table rows for " + name)
    reads = {r: {(d, s): Counter(o.reader_fn(r)(cell)) for d, s, cell, _ in rows} for r in READERS}

    per_row = []
    for day, slug, cell, whole in rows:
        entry = {"day": day, "slug": slug, "split": split_of(day),
                 "blind": day != NOT_BLIND_DAY,
                 "caveats": o.caveats(whole), "match": {}}
        for name in sets:
            entry["match"][name] = {r: reads[r][(day, slug)] == sets[name][(day, slug)] for r in READERS}
        per_row.append(entry)

    summary = {}
    agreement = {}
    for scope, pick in (("all_27", lambda e: True), ("blind_25", lambda e: e["blind"])):
        summary[scope] = {}
        for name in sets:
            summary[scope][name] = {}
            for split in ("dev", "held_out", "all"):
                chosen = [e for e in per_row if pick(e) and (split == "all" or e["split"] == split)]
                summary[scope][name][split] = _block(chosen, name)
        chosen = [e for e in per_row if pick(e)]
        differ = [e["day"] + " " + e["slug"] for e in chosen
                  if sets["r"][(e["day"], e["slug"])] != sets["reviewer"][(e["day"], e["slug"])]]
        agreement[scope] = {"rows": len(chosen), "same": len(chosen) - len(differ),
                            "differing_rows": differ}

    rule = {}
    for name in sets:
        h = summary["all_27"][name]["held_out"]
        rule[name] = {
            "held_out_retro_mismatches": h["retro_mismatches"],
            "held_out_naive_mismatches": h["naive_mismatches"],
            "retention_rule_met": h["retro_mismatches"] == 0 and h["retro_mismatches"] < h["naive_mismatches"],
        }
    rule_met_both = all(rule[name]["retention_rule_met"] for name in sets)

    retro_pairs = [p for d, s, cell, _ in rows for p in o.retro(cell)]
    stated = sum(1 for d, s, cell, _ in rows if o.retro(cell))
    totals = {
        "held": sum(1 for _, v in retro_pairs if v == "HELD"),
        "failed": sum(1 for _, v in retro_pairs if v == "FAILED"),
        "stated_outcomes": len(retro_pairs),
        "rows": len(rows),
        "rows_stating_outcomes": stated,
        "rows_without_outcomes": len(rows) - stated,
    }
    label_files = {
        "r_labels_sha256": sha256_file(os.path.join(DATA, "r-labels.txt")),
        "reviewer_original_sha256": REVIEWER_ORIGINAL_SHA256,
        "reviewer_excerpt_sha256": sha256_file(os.path.join(DATA, "reviewer-labels.txt")),
        "reviewer_excerpt_rule": EXCERPT_RULE,
    }
    return {
        "pinned_commit": PINNED_COMMIT,
        "day_readme_blobs": blobs,
        "label_files": label_files,
        "summary": summary,
        "label_set_agreement": agreement,
        "retention_rule": rule,
        "retention_rule_met_both_label_sets": rule_met_both,
        "totals": totals,
        "per_row": per_row,
    }


def main(argv):
    if len(argv) != 1:
        sys.stderr.write("DENY: score.py takes no arguments\n")
        return 2
    try:
        result = score()
    except (ScoreError, o.Deny, OSError) as exc:
        sys.stderr.write("DENY: %s\n" % exc)
        return 2
    for scope in ("all_27", "blind_25"):
        for name, _ in LABEL_SETS:
            for split in ("dev", "held_out", "all"):
                b = result["summary"][scope][name][split]
                print("scope=%s labels=%s split=%s rows=%d retro_mismatches=%d naive_mismatches=%d" % (
                    scope, name, split, b["rows"], b["retro_mismatches"], b["naive_mismatches"]))
        ag = result["label_set_agreement"][scope]
        print("scope=%s r_vs_reviewer_labels same=%d/%d" % (scope, ag["same"], ag["rows"]))
    for name, _ in LABEL_SETS:
        rr = result["retention_rule"][name]
        print("labels=%s retention_rule_met=%s" % (name, "yes" if rr["retention_rule_met"] else "no"))
    t = result["totals"]
    print("total held=%d failed=%d stated_outcomes=%d rows=%d rows_stating_outcomes=%d" % (
        t["held"], t["failed"], t["stated_outcomes"], t["rows"], t["rows_stating_outcomes"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
