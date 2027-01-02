#!/usr/bin/env python3
"""Check commit-1 and commit-2 states without using git.

Exit 3: commit-1 state (results absent).
Exit 0: commit-2 state, generated files match a byte-exact rerun, SHA256SUMS is
        exact, and the day README is valid.
Exit 1: anything else.
"""
import hashlib
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import run as r
import finalize as f

PREREG_SHA256 = "d5e043a7527bb1b604636802cc10e1f09a2a6e70f1411ff831716e84b803cc2a"
REGENERATED = ("results.json", "RESULTS.md", "demo.out", "README.md", "day-row.md")


def check(folder=HERE):
    folder = Path(folder)
    try:
        prereg = (folder / "PREREG.md").read_bytes()
        if hashlib.sha256(prereg).hexdigest() != PREREG_SHA256:
            return 1, "PREREG.md differs from its recorded digest"
        files = set(f.folder_files(folder))
        base = set(r.BASE_FILES)
        if "LIMITS.md" not in base:
            return 1, "LIMITS.md missing from the expected commit-1 file set"
        if files == base:
            return 3, "commit-1 state: waiting for results"
        complete = base | {"SHA256SUMS"} | set(r.GENERATED)
        if files != complete:
            missing = sorted(complete - files)
            extra = sorted(files - complete)
            return 1, "unexpected files or incomplete results; missing=%s; extra=%s" % (missing, extra)
        if (folder / "SHA256SUMS").read_bytes() != f.sums_bytes(folder):
            return 1, "checksum manifest does not exactly match the folder"
        result = json.loads((folder / "results.json").read_bytes())
        commit1 = result["commit1"]
        ls_remote = result["ls_remote"]
        r.validate_evidence(commit1, ls_remote)
        expected = r.build(commit1, ls_remote)
        for name in REGENERATED:
            if (folder / name).read_bytes() != expected[name]:
                return 1, "generated output differs from rerun: " + name
        row = expected["day-row.md"].decode("utf-8").rstrip("\n")
        day = folder.parent / "README.md"
        if day.is_symlink() or not day.is_file():
            return 1, "day README is missing or is a symlink"
        problems = f.day_problems(day.read_bytes().decode("utf-8"), row)
        if problems:
            return 1, "; ".join(problems)
        return 0, "commit-2 state: outputs, checksums and day README match"
    except (OSError, ValueError, KeyError, TypeError, r.Denial) as exc:
        return 1, "check failed: " + str(exc)


def main():
    if len(sys.argv) != 1:
        print("usage: python3 -I -B commit_order_check.py", file=sys.stderr)
        return 2
    code, message = check()
    print(message)
    return code


if __name__ == "__main__":
    sys.exit(main())
