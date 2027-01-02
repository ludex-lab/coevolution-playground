#!/usr/bin/env python3
"""Generate the retro-list results after commit 1 is pushed.

Usage:
  python3 -I -B run.py --out DIR --commit1 SHA --ls-remote-file FILE

DIR must be outside this folder and empty or absent. Writes results.json,
RESULTS.md, demo.out, README.md and day-row.md into DIR.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import outcome_retro as o
import score as sc

EXPERIMENT = "w72-hypothesis-outcome-retro"
BRANCH = "2027-01-02/w72-hypothesis-outcome-retro"
PAPER = "none (playground day README rows, clean-room retro utility)"
FOOTER = "Do not merge experiment PRs without Ork review."
GENERATED = ("results.json", "RESULTS.md", "demo.out", "README.md", "day-row.md")
BASE_FILES = (
    "LIMITS.md",
    "PREREG.md",
    "commit_order_check.py",
    "data/SOURCES.txt",
    "data/r-labels.txt",
    "data/reviewer-labels.txt",
    "finalize.py",
    "outcome_retro.py",
    "run.py",
    "score.py",
    "test_outcome_retro.py",
)
RULE_TEXT = ("held-out retro mismatches = 0 AND strictly fewer held-out retro "
             "mismatches than naive, evaluated on the 27-row held-out split against "
             "R labels and against reviewer labels; met only if it holds against both")
LABEL_NAMES = {"r": "R labels", "reviewer": "reviewer labels"}


class Denial(ValueError):
    """Input outside the accepted caps."""


def validate_evidence(commit1, ls_remote):
    if not isinstance(commit1, str) or re.fullmatch(r"[0-9a-f]{40}", commit1) is None:
        raise Denial("--commit1 must be 40 lowercase hexadecimal characters")
    if not isinstance(ls_remote, str):
        raise Denial("ls-remote output must be text")
    body = ls_remote[:-1] if ls_remote.endswith("\n") else ls_remote
    m = re.fullmatch(r"([0-9a-f]{40})\trefs/heads/([^\s\x00-\x1f\x7f`]+)", body)
    if m is None:
        raise Denial("ls-remote output must be one line <40 hex><TAB>refs/heads/<branch>")
    if m.group(1) != commit1:
        raise Denial("ls-remote sha differs from --commit1")
    return body


def _resolve(value):
    if not isinstance(value, str) or value == "" or "\x00" in value:
        raise Denial("a nonempty path is required")
    full = value if os.path.isabs(value) else os.getcwd().rstrip("/") + "/" + value
    current = Path("/")
    for part in full.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise Denial("parent traversal in path is not accepted")
        current = current / part
        if current.is_symlink():
            raise Denial("symlink in path: " + str(current))
    return current


def _within(child, parent):
    return child == parent or parent in child.parents


def validate_out(value):
    out = _resolve(value)
    for cand, base in ((out, HERE.absolute()), (out.resolve(), HERE.resolve())):
        if _within(cand, base) or _within(base, cand):
            raise Denial("--out must not be the experiment folder, inside it or above it")
    if out.exists():
        if not out.is_dir():
            raise Denial("--out is an existing file")
        if any(out.iterdir()):
            raise Denial("--out is not empty")
    elif not out.parent.is_dir():
        raise Denial("the parent of --out does not exist")
    return out


def json_text(value):
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def yn(flag):
    return "yes" if flag else "no"


def day_row(result):
    s = result["scores"]["summary"]["all_27"]
    h_r = s["r"]["held_out"]
    h_v = s["reviewer"]["held_out"]
    t = result["scores"]["totals"]
    text = (
        "Retro list (utility, not a confirmed finding) of stated hypothesis outcomes per day README row; "
        "held-out 2026-12-24..2027-01-01: retro mismatches %d/%d vs R labels and %d/%d vs reviewer labels, "
        "naive %d/%d and %d/%d (one-row margin over naive); gold labels were made by the builders; "
        "totals held=%d failed=%d count stated outcomes, not experiments."
    ) % (
        h_r["retro_mismatches"], h_r["rows"], h_v["retro_mismatches"], h_v["rows"],
        h_r["naive_mismatches"], h_r["rows"], h_v["naive_mismatches"], h_v["rows"],
        t["held"], t["failed"],
    )
    return "| `%s` | %s | %s |" % (EXPERIMENT, PAPER, text)


def build(commit1, ls_remote):
    line = validate_evidence(commit1, ls_remote)
    scores = sc.score()
    rows = o.read_rows(o.repo_root(), sc.FIRST_DAY, sc.HELD_OUT_LAST)
    demo = o.report(rows, "retro") + "\n" + o.report(rows, "naive")
    result = {
        "experiment": EXPERIMENT,
        "kind": "retro list from a small utility, not a confirmed finding",
        "commit1": commit1,
        "ls_remote": line,
        "ls_remote_check": ("one-line format <40 hex><TAB>refs/heads/<branch>, with the sha equal to commit1; "
                            "the remote was not queried by this program"),
        "expected_branch": BRANCH,
        "retention_rule": RULE_TEXT,
        "pinned_commit": scores["pinned_commit"],
        "day_readme_blobs": scores["day_readme_blobs"],
        "label_files": scores["label_files"],
        "scores": scores,
    }
    row = day_row(result)
    result["day_row"] = row
    files = {
        "results.json": json_text(result).encode("utf-8"),
        "RESULTS.md": results_md(result).encode("utf-8"),
        "demo.out": demo.encode("utf-8"),
        "day-row.md": (row + "\n").encode("utf-8"),
    }
    files["README.md"] = readme_md(result).encode("utf-8")
    return files


SCOPES = (("all_27", "all 27 rows"), ("blind_25", "25 blind rows"))


def score_table(result, scope):
    lines = ["| label set | split | rows | retro mismatches | naive mismatches |",
             "|---|---|---|---|---|"]
    for name, _ in sc.LABEL_SETS:
        for split in ("dev", "held_out", "all"):
            b = result["scores"]["summary"][scope][name][split]
            lines.append("| %s | %s | %d | %d | %d |" % (
                LABEL_NAMES[name], split.replace("_", "-"), b["rows"],
                b["retro_mismatches"], b["naive_mismatches"]))
    return lines


def per_day_lines(result):
    lines = []
    for name, _ in sc.LABEL_SETS:
        for split in ("dev", "held_out"):
            for d in result["scores"]["summary"]["all_27"][name][split]["per_day"]:
                lines.append("- %s, %s, %s: rows=%d retro mismatches=%d naive mismatches=%d" % (
                    LABEL_NAMES[name], split.replace("_", "-"), d["day"], d["rows"],
                    d["retro_mismatches"], d["naive_mismatches"]))
    return lines


def mismatch_lines(result, scope):
    lines = []
    for name, _ in sc.LABEL_SETS:
        for split in ("dev", "held_out"):
            b = result["scores"]["summary"][scope][name][split]
            for r in sc.READERS:
                bad = b[r + "_mismatch_rows"]
                lines.append("- %s, %s, %s: %s" % (
                    LABEL_NAMES[name], split.replace("_", "-"), r, "; ".join(bad) if bad else "none"))
    return lines


def blob_lines(result):
    return ["- `%s`: `%s`" % (b["path"], b["git_blob"]) for b in result["day_readme_blobs"]]


def results_md(result):
    s = result["scores"]
    t = s["totals"]
    lf = result["label_files"]
    out = [
        "# RESULTS: " + EXPERIMENT,
        "",
        "This is a retro list from a small utility, not a confirmed finding.",
        "",
        "## Commit order",
        "",
        "Commit 1: `%s`" % result["commit1"],
        "",
        "Recorded ls-remote line from the push step:",
        "",
        "```",
        result["ls_remote"],
        "```",
        "",
        "The generator checked only the line format and that its sha equals commit 1. "
        "It did not query the remote. See LIMITS.md.",
        "",
        "## Inputs",
        "",
        "Pinned commit for the day READMEs: `%s`." % result["pinned_commit"],
        "The day READMEs are read by relative repo path. Git blob SHAs of the day READMEs read:",
        "",
    ]
    out += blob_lines(result)
    out += [
        "",
        "Label files:",
        "",
        "- data/r-labels.txt sha256: `%s`" % lf["r_labels_sha256"],
        "- reviewer primary label file sha256: `%s`" % lf["reviewer_original_sha256"],
        "- data/reviewer-labels.txt (excerpt) sha256: `%s`" % lf["reviewer_excerpt_sha256"],
        "- Excerpt rule: " + lf["reviewer_excerpt_rule"] + ".",
        "",
        "## Label sets",
        "",
    ]
    for scope, label in SCOPES:
        ag = s["label_set_agreement"][scope]
        line = "R labels vs reviewer labels, %s: %d/%d rows agree." % (label, ag["same"], ag["rows"])
        if ag["differing_rows"]:
            line += " Differing rows: " + "; ".join(ag["differing_rows"]) + "."
        out.append(line)
    out += [
        "The reviewer saw the two 2026-12-31 rows and the rule text before labelling, "
        "so 25 rows are blind and 2 are not (see LIMITS.md).",
        "",
    ]
    for scope, label in SCOPES:
        out += ["## Scores, " + label, ""]
        out += score_table(result, scope)
        out += ["", "Mismatched rows:", ""]
        out += mismatch_lines(result, scope)
        out.append("")
    out += ["Per day (all 27 rows):", ""]
    out += per_day_lines(result)
    out += ["", "## Retention rule", "", "Rule frozen in commit 1: " + RULE_TEXT + ".", ""]
    for name, _ in sc.LABEL_SETS:
        rr = s["retention_rule"][name]
        out.append("- Against %s: held-out retro mismatches %d, naive %d, rule met: %s." % (
            LABEL_NAMES[name], rr["held_out_retro_mismatches"],
            rr["held_out_naive_mismatches"], yn(rr["retention_rule_met"])))
    out.append("- Against both label sets: rule met: %s." % yn(s["retention_rule_met_both_label_sets"]))
    hr = s["summary"]["all_27"]["r"]["held_out"]
    out += [
        "",
        "## Totals",
        "",
        "Retro reader totals: held=%d failed=%d. These %d stated outcomes come from %d rows, "
        "%d of which state outcomes. They count stated outcomes, not experiments, and include "
        "earlier versions, sensitivity runs and earlier runs." % (
            t["held"], t["failed"], t["stated_outcomes"], t["rows"], t["rows_stating_outcomes"]),
        "",
        "## Disclosures",
        "",
        "- The held-out margin over naive is one row: naive matched %d/%d held-out rows against R labels." % (
            hr["rows"] - hr["naive_mismatches"], hr["rows"]),
        "- The gold labels were made by the builders (R and the independent reviewer of the pack).",
        "- The held-out rows were already read before the rule was fixed.",
        "- File timestamps do not prove that the labels were written before the reader.",
        "- Harness and data limits are in LIMITS.md.",
        "",
        "Implementation complete, not self-verified.",
        "",
    ]
    return "\n".join(out)


def readme_md(result):
    s = result["scores"]
    t = s["totals"]
    h = s["summary"]["all_27"]["r"]["held_out"]
    out = [
        "# " + EXPERIMENT,
        "",
        "A small retro utility. It reads the result cells of the playground day READMEs "
        "(3-column table rows from 2026-12-15 to 2027-01-01, by relative repo path "
        "experiments/YYYY-MM-DD/README.md) and prints a retro list of the hypothesis "
        "outcomes (H or M labels with HELD or FAILED) each row states, with row-level caveat words. "
        "The list is not a confirmed finding.",
        "",
        "## Usage",
        "",
        "```",
        "PYTHONDONTWRITEBYTECODE=1 python3 -I -B outcome_retro.py [REPO_ROOT] [--from DATE] [--to DATE] [--reader retro|naive]",
        "PYTHONDONTWRITEBYTECODE=1 python3 -I -B score.py",
        "PYTHONDONTWRITEBYTECODE=1 python3 -I -B -m unittest discover -s . -p 'test_*.py'",
        "PYTHONDONTWRITEBYTECODE=1 python3 -I -B commit_order_check.py",
        "```",
        "",
        "Bad input prints `DENY: ...` on stderr, nothing on stdout, and exits 2.",
        "",
    ]
    for scope, label in SCOPES:
        out += ["## Scores, " + label, ""]
        out += score_table(result, scope)
        out.append("")
    out += ["Retention rule (frozen in commit 1): " + RULE_TEXT + "."]
    for name, _ in sc.LABEL_SETS:
        out.append("- Against %s: rule met: %s." % (
            LABEL_NAMES[name], yn(s["retention_rule"][name]["retention_rule_met"])))
    out += [
        "",
        "## Limits",
        "",
        "- This is a retro list, not a confirmed finding.",
        "- The held-out margin over naive is one row: naive matched %d/%d held-out rows against R labels." % (
            h["rows"] - h["naive_mismatches"], h["rows"]),
        "- The gold labels were made by the builders.",
        "- The held-out rows were already read before the rule was fixed.",
        "- Totals held=%d failed=%d count stated outcomes, not experiments (%d stated outcomes in %d rows, %d rows stating outcomes)." % (
            t["held"], t["failed"], t["stated_outcomes"], t["rows"], t["rows_stating_outcomes"]),
        "- See LIMITS.md for harness and data limits.",
        "",
        "Files: PREREG.md, LIMITS.md, RESULTS.md, results.json, demo.out, day-row.md, data/.",
        "",
    ]
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--commit1", required=True)
    parser.add_argument("--ls-remote-file", required=True)
    try:
        args = parser.parse_args(argv)
        out = validate_out(args.out)
        try:
            ls_remote = Path(args.ls_remote_file).read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            raise Denial("cannot read ls-remote file")
        files = build(args.commit1, ls_remote)
        out.mkdir(exist_ok=True)
        for name in GENERATED:
            (out / name).write_bytes(files[name])
    except Denial as exc:
        print("DENY: " + str(exc), file=sys.stderr)
        return 2
    except SystemExit as exc:
        return 2 if exc.code else 0
    print("Wrote " + ", ".join(GENERATED))
    return 0


if __name__ == "__main__":
    sys.exit(main())
