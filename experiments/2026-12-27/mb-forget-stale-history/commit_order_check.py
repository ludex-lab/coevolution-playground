"""Hardened 2-commit discipline verifier for mb-forget-stale-history.

Exit codes:
  0: Commit 2 complete; PREREG immutable, SHA256SUMS verified on disk and HEAD,
     README and day README present, and all bound artifacts match deterministic
     re-derivation byte-for-byte on disk and HEAD.
  3: Commit 1 state (PREREG + code present, results not yet committed).
  1: Integrity, immutability, cleanliness, or binding failure.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_REL = "experiments/2026-12-27/mb-forget-stale-history"
DAY_README_REL = "experiments/2026-12-27/README.md"
EXP_README_REL = f"{EXP_REL}/README.md"
PREREG_REL = f"{EXP_REL}/PREREG.md"
SUMS_REL = f"{EXP_REL}/SHA256SUMS"

COMMIT1_FILES = (
    f"{EXP_REL}/PREREG.md",
    f"{EXP_REL}/forget_sim.py",
    f"{EXP_REL}/run_experiment.py",
    f"{EXP_REL}/commit_order_check.py",
    f"{EXP_REL}/test_experiment.py",
)

BOUND_ARTIFACTS = (
    "results.json",
    "RESULTS.md",
    "audit.out",
)

COMMIT2_REQUIRED = (
    f"{EXP_REL}/results.json",
    f"{EXP_REL}/RESULTS.md",
    f"{EXP_REL}/audit.out",
    EXP_README_REL,
    SUMS_REL,
    DAY_README_REL,
)


def _git(repo_root: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        check=False,
    )


def _repo_root(start: Path) -> Path | None:
    proc = _git(start, "rev-parse", "--show-toplevel")
    if proc.returncode != 0:
        return None
    return Path(proc.stdout.decode("utf-8").strip())


def _git_show_bytes(repo_root: Path, rev: str, rel_path: str) -> bytes | None:
    proc = _git(repo_root, "show", f"{rev}:{rel_path}")
    if proc.returncode != 0:
        return None
    return proc.stdout


def _digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fail(msg: str) -> int:
    sys.stderr.write(f"FAIL: {msg}\n")
    return 1


def _parse_sums(text: str) -> dict[str, str] | None:
    parsed: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            return None
        digest, fname = parts[0].strip(), parts[1].strip()
        if fname.startswith("*"):
            fname = fname[1:]
        if len(digest) != 64:
            return None
        parsed[fname] = digest
    return parsed


def check_repo(repo_root: Path) -> int:
    status = _git(repo_root, "status", "--porcelain")
    if status.returncode != 0:
        return _fail("git status failed")
    if status.stdout.strip():
        return _fail("worktree or index is dirty")

    prereg_history = _git(
        repo_root,
        "log",
        "--reverse",
        "--format=%H",
        "--",
        PREREG_REL,
    )
    if prereg_history.returncode != 0:
        return _fail("git log failed for PREREG.md")
    prereg_commits = [
        line.strip()
        for line in prereg_history.stdout.decode("utf-8").splitlines()
        if line.strip()
    ]
    if not prereg_commits:
        return _fail("PREREG.md not found in git history")

    c1_rev = prereg_commits[0]

    # Check every commit from c1_rev..HEAD touches PREREG.md at most in c1_rev (catches modify-then-revert)
    all_since_c1 = _git(repo_root, "rev-list", "--reverse", f"{c1_rev}..HEAD")
    if all_since_c1.returncode != 0:
        return _fail("git rev-list failed")
    later_commits = [
        line.strip()
        for line in all_since_c1.stdout.decode("utf-8").splitlines()
        if line.strip()
    ]

    for rev in later_commits:
        touched = _git(
            repo_root,
            "diff-tree",
            "--no-commit-id",
            "--name-only",
            "-r",
            rev,
        )
        if touched.returncode != 0:
            return _fail(f"diff-tree failed for {rev}")
        changed = {
            line.strip()
            for line in touched.stdout.decode("utf-8").splitlines()
            if line.strip()
        }
        if PREREG_REL in changed:
            return _fail(f"PREREG.md modified after Commit 1 in {rev}")

    # Verify Commit 1 files exist in c1_rev
    for rel in COMMIT1_FILES:
        if _git_show_bytes(repo_root, c1_rev, rel) is None:
            return _fail(f"missing Commit 1 file {rel} in {c1_rev}")

    # Verify Commit 1 did not already include Commit 2 result artifacts
    for name in BOUND_ARTIFACTS:
        rel = f"{EXP_REL}/{name}"
        if _git_show_bytes(repo_root, c1_rev, rel) is not None:
            return _fail(f"result artifact {rel} present in Commit 1")
    if _git_show_bytes(repo_root, c1_rev, SUMS_REL) is not None:
        return _fail("SHA256SUMS present in Commit 1")

    # Determine whether HEAD is in Commit 1 state or Commit 2 state
    has_any_c2 = any(
        _git_show_bytes(repo_root, "HEAD", rel) is not None
        for rel in (f"{EXP_REL}/results.json", f"{EXP_REL}/RESULTS.md", f"{EXP_REL}/audit.out", SUMS_REL)
    )
    if not has_any_c2:
        if later_commits:
            return _fail("post-Commit-1 commits exist without Commit 2 artifacts")
        return 3

    # Commit 2 state: verify all Commit 1 files still exist in HEAD and on disk
    for rel in COMMIT1_FILES:
        commit_blob = _git_show_bytes(repo_root, "HEAD", rel)
        disk_path = repo_root / rel
        if commit_blob is None or not disk_path.is_file():
            return _fail(f"missing Commit 1 file {rel} at HEAD or on disk")
        if disk_path.read_bytes() != commit_blob:
            return _fail(f"disk mismatch for {rel}")

    # Verify all required Commit 2 files exist in HEAD and on disk
    for rel in COMMIT2_REQUIRED:
        commit_blob = _git_show_bytes(repo_root, "HEAD", rel)
        disk_path = repo_root / rel
        if commit_blob is None:
            return _fail(f"missing required file in HEAD: {rel}")
        if not disk_path.is_file():
            return _fail(f"missing required file on disk: {rel}")
        if disk_path.read_bytes() != commit_blob:
            return _fail(f"disk vs HEAD mismatch for {rel}")

    # Verify SHA256SUMS strictly against both disk and HEAD
    sums_blob = _git_show_bytes(repo_root, "HEAD", SUMS_REL)
    if sums_blob is None:
        return _fail("SHA256SUMS missing in HEAD")
    sums_map = _parse_sums(sums_blob.decode("utf-8"))
    if not sums_map:
        return _fail("SHA256SUMS empty or malformed")

    expected_summed = {
        "PREREG.md",
        "README.md",
        "RESULTS.md",
        "audit.out",
        "commit_order_check.py",
        "forget_sim.py",
        "results.json",
        "run_experiment.py",
        "test_experiment.py",
    }
    if set(sums_map.keys()) != expected_summed:
        return _fail(
            f"SHA256SUMS entries mismatch: got {sorted(sums_map.keys())}"
        )

    for fname, expected_digest in sums_map.items():
        rel = f"{EXP_REL}/{fname}"
        disk_path = repo_root / rel
        if not disk_path.is_file():
            return _fail(f"SHA256SUMS target missing on disk: {rel}")
        disk_digest = _digest_bytes(disk_path.read_bytes())
        if disk_digest != expected_digest:
            return _fail(f"disk digest mismatch for {rel}")
        commit_blob = _git_show_bytes(repo_root, "HEAD", rel)
        if commit_blob is None:
            return _fail(f"SHA256SUMS target missing in HEAD: {rel}")
        commit_digest = _digest_bytes(commit_blob)
        if commit_digest != expected_digest:
            return _fail(f"HEAD digest mismatch for {rel}")

    # Verify PREREG pin inside results.json
    c1_prereg_blob = _git_show_bytes(repo_root, c1_rev, PREREG_REL)
    if c1_prereg_blob is None:
        return _fail("missing PREREG.md in Commit 1")
    c1_prereg_digest = _digest_bytes(c1_prereg_blob)
    results_blob = _git_show_bytes(repo_root, "HEAD", f"{EXP_REL}/results.json")
    if results_blob is None:
        return _fail("results.json missing in HEAD")
    try:
        parsed_results = json.loads(results_blob.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return _fail("results.json invalid JSON")
    pinned = parsed_results.get("prereg_sha256_pins", {}).get("PREREG.md")
    if pinned != c1_prereg_digest:
        return _fail("prereg_sha256_pins mismatch")

    # Deterministically re-derive all bound artifacts and compare byte-for-byte
    with tempfile.TemporaryDirectory() as scratch_dir:
        run_script = repo_root / f"{EXP_REL}/run_experiment.py"
        regen = subprocess.run(
            [sys.executable, "-I", "-B", str(run_script), "--out", scratch_dir],
            capture_output=True,
            check=False,
        )
        if regen.returncode != 0:
            return _fail(
                f"deterministic re-derivation failed rc={regen.returncode}: "
                f"{regen.stderr.decode('utf-8', errors='replace').strip()}"
            )
        scratch_path = Path(scratch_dir)
        for name in BOUND_ARTIFACTS:
            rel = f"{EXP_REL}/{name}"
            fresh_bytes = (scratch_path / name).read_bytes()
            disk_bytes = (repo_root / rel).read_bytes()
            commit_bytes = _git_show_bytes(repo_root, "HEAD", rel)
            if disk_bytes != fresh_bytes:
                return _fail(f"bound artifact disk mismatch: {rel}")
            if commit_bytes != fresh_bytes:
                return _fail(f"bound artifact HEAD mismatch: {rel}")

    return 0


def main() -> int:
    root = _repo_root(SCRIPT_DIR)
    if root is None:
        return _fail("not inside a git repository")
    return check_repo(root)


if __name__ == "__main__":
    raise SystemExit(main())
