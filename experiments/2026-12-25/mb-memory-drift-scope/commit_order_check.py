"""Verify preregistration-before-results commit ordering, immutability, plus digest pins.

Exit codes:
  0: Valid prereg -> results commit sequence, clean tree, immutable prereg files, matching SHA256 pins.
  3: Clean tree at prereg commit (results commit pending).
  1: Violation (dirty tree/index, prereg modified or reverted after prereg commit, missing results, pin mismatch).
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

PREREG_FILES: Tuple[str, ...] = (
    "PREREG.md",
    "memory_drift.py",
    "run_experiment.py",
    "test_experiment.py",
    "commit_order_check.py",
)
RESULTS_FILE = "results.json"
RESULTS_MD_FILE = "RESULTS.md"
SUMS_FILE = "SHA256SUMS"


def _git(repo_root: Path, args: List[str], binary: bool = False) -> Tuple[int, bytes]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        check=False,
    )
    return proc.returncode, proc.stdout if binary else proc.stdout


def _git_text(repo_root: Path, args: List[str]) -> Tuple[int, str]:
    rc, out = _git(repo_root, args)
    return rc, out.decode("utf-8", errors="replace").strip()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_sha256sums(path: Path) -> Optional[Dict[str, str]]:
    if not path.is_file():
        return None
    mapping: Dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2:
            return None
        digest, fname = parts[0], parts[1].lstrip("./")
        mapping[fname] = digest
    return mapping


def check_commit_order(exp_dir: Path) -> Tuple[int, str]:
    exp_dir = exp_dir.resolve()
    rc, top_str = _git_text(exp_dir, ["rev-parse", "--show-toplevel"])
    if rc != 0 or not top_str:
        return 1, "FAIL: not inside a git repository"
    repo_root = Path(top_str).resolve()

    try:
        rel_dir = exp_dir.relative_to(repo_root).as_posix()
    except ValueError:
        return 1, "FAIL: experiment directory is outside repository root"

    # 1. Clean working tree and index (repo-wide AND experiment dir)
    rc, status_out = _git_text(repo_root, ["status", "--porcelain"])
    if rc != 0:
        return 1, "FAIL: git status failed"
    if status_out:
        return 1, f"FAIL: dirty working tree or index:\n{status_out}"

    # 2. Locate HEAD and latest commit touching PREREG.md
    rc, head_rev = _git_text(repo_root, ["rev-parse", "HEAD"])
    if rc != 0 or not head_rev:
        return 1, "FAIL: unable to resolve HEAD"

    prereg_rel = f"{rel_dir}/PREREG.md"
    rc, prereg_log = _git_text(repo_root, ["log", "-n", "1", "--format=%H", "--", prereg_rel])
    if rc != 0 or not prereg_log:
        return 1, f"FAIL: no commit found touching {prereg_rel}"
    prereg_commit = prereg_log.splitlines()[0].strip()

    # Verify prereg_commit does not also touch results.json or RESULTS.md
    rc, prereg_touched = _git_text(
        repo_root,
        ["diff-tree", "--no-commit-id", "--name-only", "-r", "--root", prereg_commit],
    )
    if rc != 0:
        return 1, "FAIL: unable to inspect prereg commit diff"
    prereg_touched_set = {line.strip() for line in prereg_touched.splitlines() if line.strip()}
    for forbidden in (f"{rel_dir}/{RESULTS_FILE}", f"{rel_dir}/{RESULTS_MD_FILE}"):
        if forbidden in prereg_touched_set:
            return 1, f"FAIL: prereg commit {prereg_commit[:8]} also modified {forbidden}"

    # Verify all PREREG_FILES exist in prereg_commit
    for fname in PREREG_FILES:
        spec = f"{prereg_commit}:{rel_dir}/{fname}"
        rc, _ = _git(repo_root, ["cat-file", "-e", spec])
        if rc != 0:
            return 1, f"FAIL: {fname} missing in prereg commit {prereg_commit[:8]}"

    # 3. Pending state: HEAD is the prereg commit itself
    if prereg_commit == head_rev:
        # If v2 results.json already exists in HEAD, PREREG.md was modified AFTER results -> FAIL!
        results_disk = exp_dir / RESULTS_FILE
        if results_disk.is_file():
            try:
                existing = json.loads(results_disk.read_text(encoding="utf-8"))
            except Exception:
                existing = {}
            if isinstance(existing, dict) and existing.get("schema_version") == "v2":
                return (
                    1,
                    f"FAIL: PREREG.md modified in commit {prereg_commit[:8]} after v2 {RESULTS_FILE} already existed",
                )
        return 3, f"PENDING: at prereg commit {prereg_commit[:8]} (results commit not yet added)"

    # 4. Per-commit immutability of PREREG_FILES across EVERY commit after prereg_commit
    rc, post_out = _git_text(repo_root, ["rev-list", f"{prereg_commit}..HEAD"])
    if rc != 0 or not post_out:
        return 1, "FAIL: no post-prereg commits found between prereg commit and HEAD"
    post_commits = [line.strip() for line in post_out.splitlines() if line.strip()]

    prereg_rel_set = {f"{rel_dir}/{fname}" for fname in PREREG_FILES}
    results_rel = f"{rel_dir}/{RESULTS_FILE}"
    results_touched_in_post = False

    for commit_sha in post_commits:
        rc, changed_out = _git_text(
            repo_root,
            ["diff-tree", "--no-commit-id", "--name-only", "-r", commit_sha],
        )
        if rc != 0:
            return 1, f"FAIL: unable to inspect post-prereg commit {commit_sha[:8]}"
        changed_files = {line.strip() for line in changed_out.splitlines() if line.strip()}
        tampered = sorted(prereg_rel_set.intersection(changed_files))
        if tampered:
            return (
                1,
                f"FAIL: prereg file(s) modified in post-prereg commit {commit_sha[:8]}: {', '.join(tampered)}",
            )
        if results_rel in changed_files:
            results_touched_in_post = True

    if not results_touched_in_post:
        return 1, f"FAIL: no post-prereg commit touched {results_rel}"

    # 5. Verify results.json exists in HEAD and on disk
    rc, _ = _git(repo_root, ["cat-file", "-e", f"HEAD:{results_rel}"])
    if rc != 0:
        return 1, f"FAIL: {results_rel} missing from HEAD"
    results_disk = exp_dir / RESULTS_FILE
    if not results_disk.is_file():
        return 1, f"FAIL: {RESULTS_FILE} missing on disk"

    # 6. Verify SHA256 pins: disk == prereg_commit git blob == results.json pins == SHA256SUMS
    try:
        results_data = json.loads(results_disk.read_text(encoding="utf-8"))
    except Exception as exc:
        return 1, f"FAIL: unable to parse {RESULTS_FILE}: {exc}"

    pins = results_data.get("prereg_sha256_pins")
    if not isinstance(pins, dict) or set(pins.keys()) != set(PREREG_FILES):
        return 1, "FAIL: results.json prereg_sha256_pins missing or incomplete"

    sums_map = _parse_sha256sums(exp_dir / SUMS_FILE)
    if sums_map is None:
        return 1, f"FAIL: {SUMS_FILE} missing or malformed"

    for fname in PREREG_FILES:
        fpath = exp_dir / fname
        if not fpath.is_file():
            return 1, f"FAIL: {fname} missing on disk"
        disk_digest = _sha256_bytes(fpath.read_bytes())

        rc, blob_bytes = _git(repo_root, ["show", f"{prereg_commit}:{rel_dir}/{fname}"], binary=True)
        if rc != 0:
            return 1, f"FAIL: unable to read {fname} from prereg commit {prereg_commit[:8]}"
        git_digest = _sha256_bytes(blob_bytes)

        pin_digest = pins.get(fname)
        sums_digest = sums_map.get(fname)

        if not (disk_digest == git_digest == pin_digest == sums_digest):
            return (
                1,
                f"FAIL: sha256 pin mismatch for {fname} "
                f"(disk={disk_digest[:12]}, git={git_digest[:12]}, "
                f"pin={str(pin_digest)[:12]}, sums={str(sums_digest)[:12]})",
            )

    # Also verify results.json disk digest matches HEAD blob plus checksums
    res_disk_digest = _sha256_bytes(results_disk.read_bytes())
    rc, res_blob = _git(repo_root, ["show", f"HEAD:{results_rel}"], binary=True)
    if rc != 0 or _sha256_bytes(res_blob) != res_disk_digest:
        return 1, f"FAIL: {RESULTS_FILE} disk content does not match HEAD"
    if sums_map.get(RESULTS_FILE) != res_disk_digest:
        return 1, f"FAIL: {RESULTS_FILE} digest mismatch against {SUMS_FILE}"

    return 0, f"OK: prereg={prereg_commit[:8]} -> head={head_rev[:8]} ({len(post_commits)} post-prereg commit(s), 5/5 pins verified)"


def main() -> int:
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
    code, message = check_commit_order(target)
    print(message)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
