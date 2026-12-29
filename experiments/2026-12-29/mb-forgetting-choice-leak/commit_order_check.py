#!/usr/bin/env python3
"""Check the two-commit order and the SHA256SUMS binding for this experiment.

Exit codes:
  0  commit-2 state checked (git history checked when git and a repository exist)
  1  a check failed
  3  commit-1 state: PREREG and code present, results pending

When git is unavailable or this folder is not inside a git repository, the
history checks are skipped and a clear note is printed; the file checks and the
SHA256SUMS checks still run.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
EXP_REL = "experiments/2026-12-29/mb-forgetting-choice-leak"
DAY_REL = "experiments/2026-12-29/README.md"

COMMIT1_FILES = (
    "PREREG.md",
    "choice_leak.py",
    "run_experiment.py",
    "commit_order_check.py",
    "test_choice_leak.py",
)
RESULT_ARTIFACTS = (
    "calibration.json",
    "audit.json",
    "results.json",
    "RESULTS.md",
)
COMMIT2_FILES = RESULT_ARTIFACTS + ("SHA256SUMS", "README.md")
FOOTER = "Do not merge experiment PRs without Ork review."


def fail(msg: str) -> int:
    sys.stderr.write("error: " + msg + "\n")
    return 1


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(args, cwd):
    return subprocess.run(
        ["git"] + args, cwd=str(cwd), capture_output=True, text=True, check=False
    )


def check_git_history(tool_dir: Path):
    """Return (status, message). status is 'ok', 'skip', or 'bad'."""
    if shutil.which("git") is None:
        return "skip", "git history not checked: git is not available"
    top = git(["rev-parse", "--show-toplevel"], tool_dir)
    if top.returncode != 0:
        return "skip", "git history not checked: not inside a git repository"
    root = Path(top.stdout.strip()).resolve()
    try:
        rel = tool_dir.relative_to(root).as_posix()
    except ValueError:
        return "skip", "git history not checked: folder outside repository root"
    log = git(["log", "--format=%H", "--", rel], root)
    commits = [c for c in log.stdout.split() if c]
    if not commits:
        return "skip", "git history not checked: no commits touch this folder yet"
    commits.reverse()  # oldest first
    first = commits[0]
    names = git(["show", "--pretty=format:", "--name-only", first], root)
    in_first = set()
    for line in names.stdout.splitlines():
        line = line.strip()
        if line.startswith(rel + "/"):
            in_first.add(line[len(rel) + 1:])
    missing = [f for f in COMMIT1_FILES if f not in in_first]
    if missing:
        return "bad", "commit 1 lacks: " + ", ".join(missing)
    early_results = [f for f in COMMIT2_FILES if f in in_first]
    if early_results:
        return "bad", "result files already in commit 1: " + ", ".join(early_results)
    if DAY_REL in set(l.strip() for l in names.stdout.splitlines()) and len(commits) == 1:
        return "bad", "day README present in commit 1"
    prereg_first = git(["rev-parse", f"{first}:{rel}/PREREG.md"], root)
    if prereg_first.returncode != 0:
        return "bad", "PREREG.md not found in commit 1"
    for later in commits[1:]:
        prereg_later = git(["rev-parse", f"{later}:{rel}/PREREG.md"], root)
        if prereg_later.returncode != 0 or prereg_later.stdout.strip() != prereg_first.stdout.strip():
            return "bad", f"PREREG.md changed after commit 1 (commit {later[:12]})"
    if len(commits) < 2:
        return "ok", "git history: only commit 1 exists so far; PREREG and code are in it"
    second = commits[1]
    names2 = git(["show", "--pretty=format:", "--name-only", second], root)
    in_second = set(l.strip() for l in names2.stdout.splitlines() if l.strip())
    missing2 = [f for f in COMMIT2_FILES if f"{rel}/{f}" not in in_second]
    if missing2:
        return "bad", "commit 2 lacks result files: " + ", ".join(missing2)
    if DAY_REL not in in_second:
        return "bad", "commit 2 lacks the day README"
    extra = [
        n for n in in_second
        if not (n.startswith(rel + "/") and n[len(rel) + 1:] in COMMIT2_FILES) and n != DAY_REL
    ]
    if extra:
        return "bad", "commit 2 touches files outside the results: " + ", ".join(sorted(extra))
    if len(commits) > 2:
        return "bad", f"more than two commits touch this folder ({len(commits)})"
    return "ok", "git history: commit 1 has PREREG and code, commit 2 has results only, PREREG unchanged"


def check_dir(tool_dir: Path) -> int:
    for fname in COMMIT1_FILES:
        if not (tool_dir / fname).is_file():
            return fail(f"missing commit-1 file {fname}")
    day_readme = tool_dir.parent / "README.md"
    present = [f for f in COMMIT2_FILES if (tool_dir / f).is_file()]
    if not present and not day_readme.is_file():
        status, message = check_git_history(tool_dir)
        print(message)
        if status == "bad":
            return fail("git history check failed")
        print("commit 1 state: PREREG and code present; results pending")
        return 3
    missing = [f for f in COMMIT2_FILES if not (tool_dir / f).is_file()]
    if missing:
        return fail("incomplete commit-2 state; missing " + ", ".join(missing))
    if not day_readme.is_file():
        return fail("missing day README.md")

    recorded = {}
    for lineno, raw in enumerate((tool_dir / "SHA256SUMS").read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        parts = raw.split("  ", 1)
        if len(parts) != 2:
            return fail(f"bad format in SHA256SUMS line {lineno}")
        recorded[parts[1]] = parts[0]
    required = set(COMMIT1_FILES) | set(RESULT_ARTIFACTS) | {"README.md", "../README.md"}
    lacking = sorted(required - set(recorded))
    if lacking:
        return fail("SHA256SUMS missing entries: " + ", ".join(lacking))
    for fname, expected in sorted(recorded.items()):
        target = tool_dir / fname
        if not target.is_file():
            return fail(f"SHA256SUMS references missing file {fname}")
        if sha256_file(target) != expected:
            return fail(f"SHA256 mismatch for {fname}")

    day_text = day_readme.read_text(encoding="utf-8")
    if not day_text.endswith("\n"):
        return fail("day README.md missing trailing newline")
    if "mb-forgetting-choice-leak" not in day_text:
        return fail("day README.md missing experiment row")
    if day_text.count(FOOTER) != 1 or not day_text.rstrip("\n").endswith(FOOTER):
        return fail("day README.md footer check failed")
    for marker in ("<" * 7, ">" * 7):
        if marker in day_text:
            return fail("day README.md contains a conflict marker")

    status, message = check_git_history(tool_dir)
    print(message)
    if status == "bad":
        return fail("git history check failed")
    print("commit 2 state: files checked; binding in SHA256SUMS checked")
    return 0


def main() -> int:
    return check_dir(TOOL_DIR)


if __name__ == "__main__":
    raise SystemExit(main())
