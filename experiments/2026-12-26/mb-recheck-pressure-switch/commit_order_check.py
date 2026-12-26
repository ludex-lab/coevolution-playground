"""Hardened 2-commit / 4-commit discipline verifier for mb-recheck-pressure-switch.

Exit codes:
  0: Results commit valid (immutable PREREG.md, code pins + strict SHA256SUMS + READMEs + byte-identical deterministic results)
  3: Prereg/code commit valid and awaiting its results commit (c1 before c2, or c3 before c4)
  1: Violation detected (dirty tree, PREREG tamper, modify-then-revert, missing deliverable, pin/hash mismatch, or content drift)
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Dict, List, Optional

EXP_DIR = Path(__file__).resolve().parent
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

import recheck_sim
import run_experiment

COMMIT1_FILES = (
    "PREREG.md",
    "recheck_sim.py",
    "run_experiment.py",
    "commit_order_check.py",
    "test_experiment.py",
)
CODE_FILES = (
    "recheck_sim.py",
    "run_experiment.py",
    "commit_order_check.py",
    "test_experiment.py",
)
RESULT_FILES = ("results.json", "RESULTS.md")
REQUIRED_EXP_SUM_FILES = (
    "PREREG.md",
    "README.md",
    "RESULTS.md",
    "commit_order_check.py",
    "recheck_sim.py",
    "results.json",
    "run_experiment.py",
    "test_experiment.py",
)


def _git(repo_root: Path, args: List[str], binary: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo_root), *args],
        capture_output=True,
        text=not binary,
        check=False,
    )


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_sums_strict(sums_text: str) -> Optional[Dict[str, str]]:
    table: Dict[str, str] = {}
    for line in sums_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        parts = stripped.split()
        if len(parts) != 2 or len(parts[0]) != 64:
            return None
        digest, fname = parts
        if fname in table:
            return None
        table[fname] = digest
    return table


def _git_blob(repo_root: Path, rev: str, rel_path: str) -> Optional[bytes]:
    proc = _git(repo_root, ["show", f"{rev}:{rel_path}"], binary=True)
    if proc.returncode != 0:
        return None
    return proc.stdout


def _git_blob_hash(repo_root: Path, rev: str, rel_path: str) -> Optional[str]:
    blob = _git_blob(repo_root, rev, rel_path)
    return None if blob is None else _sha256_bytes(blob)


def check_commit_order(exp_dir: Path) -> int:
    exp_dir = exp_dir.resolve()
    top = _git(exp_dir, ["rev-parse", "--show-toplevel"])
    if top.returncode != 0:
        print("FAIL: not inside a git repository")
        return 1
    repo_root = Path(top.stdout.strip()).resolve()
    try:
        rel_exp = exp_dir.relative_to(repo_root).as_posix()
        rel_day = exp_dir.parent.relative_to(repo_root).as_posix()
    except ValueError:
        print("FAIL: experiment directory is outside git repository")
        return 1

    # 1. Clean working tree and clean index required.
    status = _git(repo_root, ["status", "--porcelain"])
    if status.returncode != 0 or status.stdout.strip():
        print("FAIL: working tree or index is not clean")
        return 1

    # 2. Locate earliest commit introducing PREREG.md.
    prereg_rel = f"{rel_exp}/PREREG.md"
    log_proc = _git(repo_root, ["log", "--reverse", "--format=%H", "--", prereg_rel])
    if log_proc.returncode != 0 or not log_proc.stdout.strip():
        print("FAIL: PREREG.md has no git commit history")
        return 1
    prereg_rev = log_proc.stdout.strip().splitlines()[0]

    head_proc = _git(repo_root, ["rev-parse", "HEAD"])
    if head_proc.returncode != 0:
        print("FAIL: unable to resolve HEAD")
        return 1
    head_rev = head_proc.stdout.strip()

    # 3. Verify all Commit 1 files exist in prereg_rev and no result files existed yet.
    for fname in COMMIT1_FILES:
        if _git_blob_hash(repo_root, prereg_rev, f"{rel_exp}/{fname}") is None:
            print(f"FAIL: missing Commit 1 file {fname} at {prereg_rev[:10]}")
            return 1
    for rname in RESULT_FILES:
        if _git_blob_hash(repo_root, prereg_rev, f"{rel_exp}/{rname}") is not None:
            print(f"FAIL: result file {rname} already present in prereg commit {prereg_rev[:10]}")
            return 1

    # 4. Walk every commit after prereg_rev: PREREG.md is strictly immutable; code and results cannot mix in one commit.
    later_revs_proc = _git(repo_root, ["rev-list", "--reverse", f"{prereg_rev}..HEAD"])
    if later_revs_proc.returncode != 0:
        print("FAIL: unable to list commits after prereg commit")
        return 1
    later_revs = [r for r in later_revs_proc.stdout.strip().splitlines() if r]

    code_rel_set = {f"{rel_exp}/{fname}" for fname in CODE_FILES}
    res_rel_set = {f"{rel_exp}/{rname}" for rname in RESULT_FILES}

    latest_code_rev = prereg_rev
    latest_results_rev: Optional[str] = None
    code_rev_idx = -1
    results_rev_idx = -1

    for idx, rev in enumerate(later_revs):
        diff_proc = _git(repo_root, ["diff-tree", "--no-commit-id", "--name-only", "-r", rev])
        if diff_proc.returncode != 0:
            print(f"FAIL: diff-tree failed on {rev[:10]}")
            return 1
        touched = set(diff_proc.stdout.strip().splitlines())
        if prereg_rel in touched:
            print(f"FAIL: PREREG.md modified after prereg in {rev[:10]}")
            return 1
        touches_code = bool(code_rel_set.intersection(touched))
        touches_res = bool(res_rel_set.intersection(touched))
        if touches_code and touches_res:
            print(f"FAIL: code and result files mixed in single commit {rev[:10]}")
            return 1
        if touches_code:
            latest_code_rev = rev
            code_rev_idx = idx
        if touches_res:
            latest_results_rev = rev
            results_rev_idx = idx

    # 5. Case A: No results commit yet (Commit 1 state).
    if latest_results_rev is None:
        for rname in RESULT_FILES:
            if (exp_dir / rname).is_file() or _git_blob_hash(repo_root, "HEAD", f"{rel_exp}/{rname}") is not None:
                print(f"FAIL: {rname} present without results commit")
                return 1
        if head_rev == prereg_rev:
            print("OK: Commit 1 state verified (prereg + code committed, awaiting Commit 2 results)")
            return 3
        print("FAIL: commits after prereg without results")
        return 1

    # 6. Case B: Code commit landed AFTER the latest results commit (e.g., c3 awaiting c4, OR modify-then-revert tamper).
    if code_rev_idx > results_rev_idx:
        results_path = exp_dir / "results.json"
        if results_path.is_file():
            try:
                old_payload = json.loads(results_path.read_text(encoding="utf-8"))
                old_pins = old_payload.get("prereg_sha256_pins", {})
                if isinstance(old_pins, dict) and all(
                    old_pins.get(fname) == _git_blob_hash(repo_root, "HEAD", f"{rel_exp}/{fname}")
                    for fname in COMMIT1_FILES
                ):
                    print("FAIL: code file modified then reverted after results commit")
                    return 1
            except (OSError, json.JSONDecodeError):
                old_pins = None
        if head_rev == latest_code_rev:
            print("OK: Code revision committed after prior results; awaiting refreshed results commit")
            return 3
        print("FAIL: unpinned commits after latest code revision without results refresh")
        return 1

    # 7. Case C: Results commit landed AFTER latest code commit (c2 or c4).
    # Verify all required deliverables exist in HEAD and on disk (F1 + F4).
    day_readme_rel = f"{rel_day}/README.md"
    day_readme_disk = exp_dir.parent / "README.md"
    if _git_blob(repo_root, "HEAD", day_readme_rel) is None or not day_readme_disk.is_file():
        print("FAIL: day index README.md missing from HEAD or disk")
        return 1

    required_exp_deliverables = ("SHA256SUMS", "results.json", "RESULTS.md", "README.md")
    for fname in required_exp_deliverables:
        if _git_blob(repo_root, "HEAD", f"{rel_exp}/{fname}") is None:
            print(f"FAIL: {fname} missing from HEAD")
            return 1
        if not (exp_dir / fname).is_file():
            print(f"FAIL: {fname} missing on disk")
            return 1

    # 8. Strict SHA256SUMS verification across disk and HEAD for all 8 required experiment files.
    sums_disk_bytes = (exp_dir / "SHA256SUMS").read_bytes()
    sums_head_bytes = _git_blob(repo_root, "HEAD", f"{rel_exp}/SHA256SUMS")
    if sums_head_bytes is None or sums_disk_bytes != sums_head_bytes:
        print("FAIL: SHA256SUMS disk vs HEAD mismatch")
        return 1
    sums_table = _parse_sums_strict(sums_disk_bytes.decode("utf-8"))
    if sums_table is None:
        print("FAIL: broken SHA256SUMS format")
        return 1
    for fname in REQUIRED_EXP_SUM_FILES:
        sum_digest = sums_table.get(fname)
        if sum_digest is None:
            print(f"FAIL: {fname} missing from SHA256SUMS")
            return 1
        disk_digest = _sha256_bytes((exp_dir / fname).read_bytes())
        head_digest = _git_blob_hash(repo_root, "HEAD", f"{rel_exp}/{fname}")
        if not (sum_digest == disk_digest == head_digest):
            print(f"FAIL: SHA256SUMS mismatch for {fname}")
            return 1

    # 9. Verify results.json master_seed and prereg_sha256_pins across disk, latest_code_rev, prereg_rev, HEAD, plus SHA256SUMS.
    results_disk_bytes = (exp_dir / "results.json").read_bytes()
    results_head_bytes = _git_blob(repo_root, "HEAD", f"{rel_exp}/results.json")
    if results_head_bytes is None or results_disk_bytes != results_head_bytes:
        print("FAIL: results.json disk vs HEAD mismatch")
        return 1
    try:
        payload = json.loads(results_disk_bytes.decode("utf-8"))
    except json.JSONDecodeError as exc:
        print(f"FAIL: invalid results.json: {exc}")
        return 1

    if payload.get("master_seed") != recheck_sim.MASTER_SEED:
        print("FAIL: results.json master_seed mismatch")
        return 1

    pins = payload.get("prereg_sha256_pins")
    if not isinstance(pins, dict):
        print("FAIL: missing prereg_sha256_pins in results.json")
        return 1

    for fname in COMMIT1_FILES:
        pin_hash = pins.get(fname)
        if not isinstance(pin_hash, str):
            print(f"FAIL: missing pin for {fname}")
            return 1
        rel_file = f"{rel_exp}/{fname}"
        disk_hash = _sha256_bytes((exp_dir / fname).read_bytes())
        head_hash = _git_blob_hash(repo_root, "HEAD", rel_file)
        ref_rev = prereg_rev if fname == "PREREG.md" else latest_code_rev
        ref_hash = _git_blob_hash(repo_root, ref_rev, rel_file)
        if not (pin_hash == disk_hash == head_hash == ref_hash == sums_table.get(fname)):
            print(f"FAIL: sha256 pin mismatch for {fname}")
            return 1

    # 10. Deterministic content binding: regenerate results.json and RESULTS.md at MASTER_SEED and verify exact byte match.
    rebuilt_payload = run_experiment.build_results_payload(recheck_sim.MASTER_SEED, exp_dir)
    rebuilt_json_bytes = (json.dumps(rebuilt_payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    rebuilt_md_bytes = run_experiment.render_results_md(rebuilt_payload).encode("utf-8")

    if results_disk_bytes != rebuilt_json_bytes or results_head_bytes != rebuilt_json_bytes:
        print("FAIL: results.json does not match deterministic regeneration at MASTER_SEED")
        return 1

    md_disk_bytes = (exp_dir / "RESULTS.md").read_bytes()
    md_head_bytes = _git_blob(repo_root, "HEAD", f"{rel_exp}/RESULTS.md")
    if md_head_bytes is None or md_disk_bytes != rebuilt_md_bytes or md_head_bytes != rebuilt_md_bytes:
        print("FAIL: RESULTS.md does not match deterministic regeneration at MASTER_SEED")
        return 1

    print("OK: Results state verified (immutable PREREG.md, strict SHA256SUMS, READMEs, plus byte-identical deterministic results)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify 2-commit / 4-commit discipline.")
    parser.add_argument("--exp-dir", type=Path, default=EXP_DIR)
    args = parser.parse_args()
    return check_commit_order(args.exp_dir)


if __name__ == "__main__":
    raise SystemExit(main())
