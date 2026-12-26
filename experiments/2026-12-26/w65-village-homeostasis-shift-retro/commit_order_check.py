"""Hardened 2-commit / 4-commit discipline, integrity, and byte-binding verifier for w65-village-homeostasis-shift-retro.

Exit codes:
  0 : Results commit complete; worktree clean, PREREG/simulator/fixtures immutable since Commit 1,
      SHA256SUMS exact (disk + HEAD), both READMEs present, and all bound artifacts
      (results_main.out, demo.out, results.json, RESULTS.md, audit.out) match deterministic
      re-derivation byte-for-byte.
  3 : Code/prereg commit staged (c1 or v2 harness c3); matching results/SHA256SUMS commit pending.
  1 : Any policy violation, missing file, tamper, or dirty worktree.
"""
import hashlib
import os
import subprocess
import sys

sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))
if H not in sys.path:
    sys.path.insert(0, H)
import run_experiment as RE

EXP_REL = "experiments/2026-12-26/w65-village-homeostasis-shift-retro"
DAY_README_REL = "experiments/2026-12-26/README.md"
FOOTER = "Do not merge experiment PRs without Ork review."

C1_FROZEN_STATIC = (
    "PREREG.md",
    "homeostasis_retro.py",
    "audit.py",
    "check.py",
)

C1_HARNESS = (
    "run_experiment.py",
    "commit_order_check.py",
    "test_experiment.py",
)

C1_STATIC = C1_FROZEN_STATIC + C1_HARNESS

C2_REQUIRED = (
    "results_main.out",
    "demo.out",
    "audit.out",
    "results.json",
    "SHA256SUMS",
    "RESULTS.md",
    "README.md",
)

FAST_BOUND_ARTIFACTS = ("results_main.out", "demo.out", "results.json", "RESULTS.md")
BOUND_ARTIFACTS = FAST_BOUND_ARTIFACTS + ("audit.out",)


def git_run(repo_root, args):
    return subprocess.run(
        ["git", "-C", repo_root] + args,
        capture_output=True,
        text=True,
    )


def git_bytes(repo_root, args):
    return subprocess.run(
        ["git", "-C", repo_root] + args,
        capture_output=True,
    )


def fail(msg):
    sys.stderr.write(f"FAIL: {msg}\n")
    return 1


def sha256_bytes(blob):
    return hashlib.sha256(blob).hexdigest()


def verify_repo(repo_root):
    # 1. Clean worktree and index check (fast)
    st = git_run(repo_root, ["status", "--porcelain"])
    if st.returncode != 0:
        return fail(f"git status failed: {st.stderr.strip()}")
    if st.stdout.strip():
        return fail("worktree or index is dirty")

    exp_dir = os.path.join(repo_root, EXP_REL)
    if not os.path.isdir(exp_dir):
        return fail(f"missing experiment directory {EXP_REL}")

    # 2. List files in HEAD under EXP_REL
    ls_head = git_run(repo_root, ["ls-tree", "-r", "--name-only", "HEAD", "--", EXP_REL])
    if ls_head.returncode != 0:
        return fail("git ls-tree failed")
    head_rel_files = set()
    prefix = EXP_REL + "/"
    for line in ls_head.stdout.splitlines():
        if line.startswith(prefix):
            head_rel_files.add(line[len(prefix):])

    c1_frozen = set(C1_FROZEN_STATIC)
    for f in head_rel_files:
        if f.startswith("fixtures/") and f.endswith(".args"):
            c1_frozen.add(f)
        elif f.startswith("pinned/") and f.endswith(".out"):
            c1_frozen.add(f)
    c1_files = c1_frozen | set(C1_HARNESS)

    missing_c1 = sorted(f for f in C1_STATIC if f not in head_rel_files)
    if missing_c1:
        return fail(f"missing Commit 1 files in HEAD: {missing_c1}")

    fx_count = sum(1 for f in head_rel_files if f.startswith("fixtures/") and f.endswith(".args"))
    pin_count = sum(1 for f in head_rel_files if f.startswith("pinned/") and f.endswith(".out"))
    if fx_count != 25 or pin_count != 25:
        return fail(f"expected 25 fixtures and 25 pinned files, got {fx_count} and {pin_count}")

    # 3. Commit order & immutability (supports c1->c2 and c1->c2->c3->c4)
    log = git_run(repo_root, ["log", "--reverse", "--format=%H", "--", EXP_REL])
    if log.returncode != 0:
        return fail("git log failed")
    commits = [c for c in log.stdout.splitlines() if c.strip()]
    if not commits:
        return fail(f"no commits touching {EXP_REL}")

    c1_commit = commits[0]
    c1_touched = git_run(repo_root, ["diff-tree", "--no-commit-id", "--name-only", "-r", "--root", c1_commit, "--", EXP_REL])
    c1_touched_set = {line[len(prefix):] for line in c1_touched.stdout.splitlines() if line.startswith(prefix)}
    if not set(C1_STATIC).issubset(c1_touched_set):
        return fail("first commit did not introduce all core Commit 1 files")
    if any(f in c1_touched_set for f in C2_REQUIRED):
        return fail("first commit must not contain Commit 2 result files")

    last_code_idx = 0
    last_c2_idx = -1
    harness_set = set(C1_HARNESS)
    c2_set = set(C2_REQUIRED)
    for idx, commit_sha in enumerate(commits[1:], start=1):
        dt = git_run(repo_root, ["diff-tree", "--no-commit-id", "--name-only", "-r", commit_sha, "--", EXP_REL])
        touched = {line[len(prefix):] for line in dt.stdout.splitlines() if line.startswith(prefix)}
        mutated_frozen = sorted(f for f in touched if f in c1_frozen)
        if mutated_frozen:
            return fail(f"frozen Commit 1 files mutated after Commit 1 in {commit_sha[:8]}: {mutated_frozen}")
        touches_harness = bool(touched & harness_set)
        touches_c2 = bool(touched & c2_set)
        if touches_harness and touches_c2:
            return fail(f"mixed harness and result commit in {commit_sha[:8]}")
        if touches_harness:
            last_code_idx = idx
        if touches_c2:
            last_c2_idx = idx

    # If latest code/harness commit is not yet followed by a results/SHA256SUMS commit -> exit 3
    if last_c2_idx < last_code_idx:
        for f in sorted(c1_files):
            if not os.path.isfile(os.path.join(exp_dir, f)):
                return fail(f"missing Commit 1 file on disk: {f}")
        sys.stdout.write("OK: code/prereg commit staged (results/SHA256SUMS commit pending)\n")
        return 3

    # 4. Required Commit 2 files + day README on disk and in HEAD
    missing_c2 = sorted(f for f in C2_REQUIRED if f not in head_rel_files)
    if missing_c2:
        return fail(f"missing Commit 2 files in HEAD: {missing_c2}")

    for f in sorted(c1_files | c2_set):
        if not os.path.isfile(os.path.join(exp_dir, f)):
            return fail(f"missing file on disk: {f}")

    day_disk = os.path.join(repo_root, DAY_README_REL)
    if not os.path.isfile(day_disk):
        return fail(f"missing day index on disk: {DAY_README_REL}")
    day_head = git_bytes(repo_root, ["show", f"HEAD:{DAY_README_REL}"])
    if day_head.returncode != 0:
        return fail(f"missing day index in HEAD: {DAY_README_REL}")
    with open(day_disk, "rb") as fh:
        day_disk_bytes = fh.read()
    if day_disk_bytes != day_head.stdout:
        return fail("day index disk bytes differ from HEAD")
    day_text = day_disk_bytes.decode("utf-8")
    if "w65-village-homeostasis-shift-retro" not in day_text:
        return fail("day index missing w65-village-homeostasis-shift-retro row")
    if day_text.count(FOOTER) != 1 or not day_text.rstrip("\n").endswith(FOOTER):
        return fail("day index footer must appear exactly once at the end")
    for marker in ("<<<" + "<<<<", ">>>" + ">>>>", "===" + "===="):
        if marker in day_text:
            return fail("conflict marker detected in day index")

    # 5. Strict SHA256SUMS verification (disk + HEAD)
    sums_disk_path = os.path.join(exp_dir, "SHA256SUMS")
    sums_head = git_bytes(repo_root, ["show", f"HEAD:{EXP_REL}/SHA256SUMS"])
    if sums_head.returncode != 0:
        return fail("SHA256SUMS missing in HEAD")
    with open(sums_disk_path, "rb") as fh:
        sums_disk_bytes = fh.read()
    if sums_disk_bytes != sums_head.stdout:
        return fail("SHA256SUMS disk bytes differ from HEAD")

    c2_req = set(C2_REQUIRED)
    c2_req.remove("SHA256SUMS")
    expected_listed = set(c1_files) | c2_req
    listed = {}
    for raw_line in sums_disk_bytes.decode("ascii").splitlines():
        if not raw_line.strip():
            continue
        if "  " not in raw_line:
            return fail(f"invalid entry in SHA256SUMS: {raw_line}")
        digest, rel = raw_line.split("  ", 1)
        if len(digest) != 64 or not all(ch in "0123456789abcdef" for ch in digest):
            return fail(f"invalid hex digest in SHA256SUMS for {rel}")
        if rel in listed:
            return fail(f"duplicate SHA256SUMS entry: {rel}")
        listed[rel] = digest

    missing_in_sums = sorted(expected_listed - set(listed.keys()))
    if missing_in_sums:
        return fail(f"SHA256SUMS missing required entries: {missing_in_sums}")

    for rel, expected_digest in sorted(listed.items()):
        disk_p = os.path.join(exp_dir, rel)
        if not os.path.isfile(disk_p):
            return fail(f"SHA256SUMS file missing on disk: {rel}")
        with open(disk_p, "rb") as fh:
            d_bytes = fh.read()
        if sha256_bytes(d_bytes) != expected_digest:
            return fail(f"SHA256SUMS disk mismatch for {rel}")
        h_res = git_bytes(repo_root, ["show", f"HEAD:{EXP_REL}/{rel}"])
        if h_res.returncode != 0:
            return fail(f"SHA256SUMS file missing in HEAD: {rel}")
        if sha256_bytes(h_res.stdout) != expected_digest:
            return fail(f"SHA256SUMS HEAD mismatch for {rel}")

    # 6. Fast deterministic byte-for-byte binding of locked-seed artifacts
    prereg_head = git_bytes(repo_root, ["show", f"HEAD:{EXP_REL}/PREREG.md"])
    if prereg_head.returncode != 0:
        return fail("PREREG.md missing in HEAD")
    derived = RE.render_locked_artifacts(prereg_head.stdout)
    for rel in FAST_BOUND_ARTIFACTS:
        expected_blob = derived[rel]
        with open(os.path.join(exp_dir, rel), "rb") as fh:
            disk_blob = fh.read()
        if disk_blob != expected_blob:
            return fail(f"locked-seed deterministic mismatch on disk for {rel}")
        h_blob = git_bytes(repo_root, ["show", f"HEAD:{EXP_REL}/{rel}"])
        if h_blob.returncode != 0 or h_blob.stdout != expected_blob:
            return fail(f"locked-seed deterministic mismatch in HEAD for {rel}")

    # 7. Deterministic byte-for-byte binding of audit.out (runs last)
    expected_audit = RE.render_audit_bytes()
    with open(os.path.join(exp_dir, "audit.out"), "rb") as fh:
        disk_audit = fh.read()
    if disk_audit != expected_audit:
        return fail("audit.out deterministic mismatch on disk")
    h_audit = git_bytes(repo_root, ["show", f"HEAD:{EXP_REL}/audit.out"])
    if h_audit.returncode != 0 or h_audit.stdout != expected_audit:
        return fail("audit.out deterministic mismatch in HEAD")

    sys.stdout.write("OK: commit discipline, SHA256SUMS, READMEs, and byte binding (incl. audit.out) verified\n")
    return 0


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if len(argv) == 2 and argv[0] == "--repo":
        repo_root = os.path.realpath(argv[1])
    elif not argv:
        top = git_run(H, ["rev-parse", "--show-toplevel"])
        if top.returncode != 0:
            return fail("not inside a git repository")
        repo_root = top.stdout.strip()
    else:
        return fail("usage: commit_order_check.py [--repo DIR]")
    return verify_repo(repo_root)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
