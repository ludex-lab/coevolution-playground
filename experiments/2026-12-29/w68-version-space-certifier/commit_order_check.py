#!/usr/bin/env python3
"""Commit-state check for w68-version-space-certifier.

Exit 3: commit-1 state (no result files), PREREG.md matches its pinned digest.
Exit 0: commit-2 state, results.json and demo.out match a deterministic rerun with the
locked seed, k=4, 900 tasks, regime out; SHA256SUMS covers exactly the other files here.
Exit 1: any mismatch or partial state.
Does not use git history.
"""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

PREREG_SHA256 = "28dd022886ab9b2ef8d53d137d5fd203d68811a058691daea19ec8debc01487d"
RESULT_FILES = ("results.json", "demo.out", "SHA256SUMS", "README.md")


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def folder_files(folder):
    return sorted(n for n in os.listdir(folder) if os.path.isfile(os.path.join(folder, n)))


def check_sums(folder):
    sums = os.path.join(folder, "SHA256SUMS")
    if not os.path.isfile(sums):
        return False, "SHA256SUMS missing"
    listed = {}
    for line in open(sums, encoding="utf-8").read().splitlines():
        parts = line.split("  ", 1)
        if len(parts) != 2:
            return False, "malformed checksum line"
        name = parts[1]
        if name.startswith("*"):
            name = name[1:]
        if "/" in name or name in ("..", ".") or name == "SHA256SUMS":
            return False, "SHA256SUMS names a path outside this folder or itself"
        if name in listed:
            return False, "duplicate entry"
        listed[name] = parts[0]
    expected = set(folder_files(folder)) - {"SHA256SUMS"}
    if set(listed) != expected:
        return False, "SHA256SUMS does not cover exactly the other files in this folder"
    for name, h in listed.items():
        if sha(os.path.join(folder, name)) != h:
            return False, "checksum mismatch: " + name
    return True, "ok"


def verify_against_rerun(folder, seed, tasks, k, regime):
    import vs_certifier as m
    res = m.build_results(seed, tasks, k, regime)
    want_json = m.results_text(res)
    want_demo = m.demo_text(res)
    try:
        got_json = open(os.path.join(folder, "results.json"), encoding="utf-8").read()
        got_demo = open(os.path.join(folder, "demo.out"), encoding="utf-8").read()
    except OSError as e:
        return False, str(e)
    if got_json != want_json:
        return False, "results.json differs from deterministic rerun"
    if got_demo != want_demo:
        return False, "demo.out differs from deterministic rerun"
    ok, why = check_sums(folder)
    if not ok:
        return False, why
    return True, "ok"


def main():
    prereg = os.path.join(HERE, "PREREG.md")
    if not os.path.isfile(prereg) or sha(prereg) != PREREG_SHA256:
        print("PREREG.md does not match its pinned digest")
        return 1
    present = [n for n in RESULT_FILES if os.path.lexists(os.path.join(HERE, n))]
    if not present:
        print("commit-1 state: PREREG.md pinned, no result files")
        return 3
    if len(present) != len(RESULT_FILES):
        print("partial result state: " + ", ".join(present))
        return 1
    import vs_certifier as m
    seed = m.locked_seed(open(prereg, "rb").read())
    ok, why = verify_against_rerun(HERE, seed, m.LOCKED_TASKS, m.LOCKED_K, m.LOCKED_REGIME)
    print(why if not ok else "commit-2 state: results match rerun, seed " + str(seed))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
