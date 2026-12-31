#!/usr/bin/env python3
"""Commit-state check for w70-test-run-receipt. Stdlib only, no git.

Usage: python3 -I -B commit_order_check.py [--repo-root ROOT]

Exit 3: commit-1 state. PREREG.md matches its pinned digest and no commit-2 file exists.
Exit 0: commit-2 state. Every commit-2 file exists, SHA256SUMS is exact, results.json
        recomputes from declared.json, receipts.json and ground_truth.json, RESULTS.md,
        README.md and the day-README row rebuild from results.json, the day README is
        valid, and, when --repo-root is given, declared.json matches a fresh AST
        extraction of the corpus.
Exit 1: any other state or any mismatch.
"""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import real_run_harness as h  # noqa: E402

PREREG_DIGEST = "fad114948c847ea17b7e07d5ff361b811d362225fb98c1b6b5c3795b8f231bf2"
COMMIT1_FILES = (
    "PREREG.md",
    "PACK.md",
    "DONE-WHEN.md",
    "run_receipt.py",
    "real_run_harness.py",
    "test_run_receipt.py",
    "commit_order_check.py",
)


def digest_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def read_text(path):
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def check(folder=HERE, repo_root=None):
    problems = []
    for n in COMMIT1_FILES:
        p = os.path.join(folder, n)
        if os.path.islink(p) or not os.path.isfile(p):
            problems.append("commit-1 file missing: " + n)
    prereg = os.path.join(folder, "PREREG.md")
    if os.path.isfile(prereg) and digest_file(prereg) != PREREG_DIGEST:
        problems.append("PREREG.md digest differs from the pinned digest")
    present = [n for n in h.COMMIT2_FILES if os.path.lexists(os.path.join(folder, n))]
    day_path = os.path.join(os.path.dirname(folder), "README.md")
    if problems:
        return 1, problems
    if not present:
        if os.path.isfile(day_path):
            probs = h.day_readme_problems(read_text(day_path), None)
            if probs:
                return 1, probs
        return 3, ["commit-1 state: PREREG.md pinned, no commit-2 files"]
    missing = [n for n in h.COMMIT2_FILES if n not in present]
    if missing:
        return 1, ["partial commit-2 state, missing: " + ", ".join(missing)]
    for n in os.listdir(folder):
        if n.endswith(".pyc") or n == "__pycache__" or n.endswith(".html"):
            problems.append("unexpected file: " + n)
    if read_text(os.path.join(folder, "SHA256SUMS")) != h.sums_text(folder):
        problems.append("digest list SHA256SUMS is not exact")
    if "../README.md" in read_text(os.path.join(folder, "SHA256SUMS")):
        problems.append("digest list SHA256SUMS lists the day README")
    try:
        stored, res = h.recompute_results(folder)
    except Exception as e:  # malformed outputs
        return 1, problems + ["cannot recompute results: %s" % type(e).__name__]
    sha = stored.get("commit1")
    if not isinstance(sha, str) or len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
        problems.append("results.json lacks a 40-hex commit1")
        sha = ""
    core = dict(stored)
    core.pop("commit1", None)
    if core != res:
        problems.append("results.json differs from a recomputation of the raw outputs")
    if stored.get("mode") != "locked":
        problems.append("results.json is not from the locked mode")
    if stored.get("folders") != [n for _, n in h.CORPUS]:
        problems.append("results.json does not cover the 14 corpus folders")
    res["commit1"] = sha
    if read_text(os.path.join(folder, "RESULTS.md")) != h.render_results_md(res):
        problems.append("RESULTS.md differs from the text rebuilt from results.json")
    if read_text(os.path.join(folder, "README.md")) != h.render_readme(res):
        problems.append("README.md differs from the text rebuilt from results.json")
    if not os.path.isfile(day_path) or os.path.islink(day_path):
        problems.append("day README missing")
    else:
        problems.extend(h.day_readme_problems(read_text(day_path), h.render_row(res)))
    if repo_root is not None:
        try:
            fresh = h.fresh_declared(repo_root, range(len(h.CORPUS)))
            if fresh != h.load_json(os.path.join(folder, "declared.json")):
                problems.append("declared.json differs from a fresh AST extraction")
        except Exception as e:
            problems.append("fresh AST extraction failed: %s" % e)
    if problems:
        return 1, problems
    return 0, ["commit-2 state: outputs consistent"]


def main(argv):
    repo_root = None
    if len(argv) == 2 and argv[0] == "--repo-root":
        repo_root = argv[1]
    elif argv:
        print("usage: commit_order_check.py [--repo-root ROOT]", file=sys.stderr)
        return 1
    code, notes = check(HERE, repo_root)
    for n in notes:
        print(n)
    print("exit %d" % code)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
