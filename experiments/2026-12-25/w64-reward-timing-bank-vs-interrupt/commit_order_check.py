"""Two-commit order and prereg sha256 pin verifier for W64 (stdlib only).

Exit codes:
  0 : Commit 1 (prereg+code+fixtures+tests) precedes Commit 2 (results+README+SHA256SUMS),
      every Commit 1 file is immutable across all subsequent commits, working tree and index
      are clean, all result artifacts exist, and all sha256 pins match across disk, git c1,
      results.json["prereg_sha256_pins"], plus SHA256SUMS.
  3 : Pending state right after Commit 1 (prereg commit present, no results commit yet).
  1 : Any violation or tampering detected.
"""
import hashlib
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True

CORE_C1_FILES = (
    "PREREG.md",
    "reward_timing.py",
    "audit.py",
    "check.py",
    "run_experiment.py",
    "commit_order_check.py",
    "test_experiment.py",
)

RESULT_FILES = (
    "results.json",
    "RESULTS.md",
    "results_main.out",
    "demo.out",
    "audit.out",
    "check.out",
    "SHA256SUMS",
    "README.md",
)

FORBIDDEN_IN_C1 = (
    "results.json",
    "RESULTS.md",
    "results_main.out",
    "demo.out",
    "audit.out",
    "check.out",
    "SHA256SUMS",
)


def run_git(repo_root, args):
    proc = subprocess.run(
        ["git"] + list(args),
        cwd=repo_root,
        capture_output=True,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def parse_sums(path):
    out = {}
    with open(path, "r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.rstrip("\n")
            if not line:
                continue
            parts = line.split("  ", 1)
            if len(parts) != 2:
                return None
            digest, rel = parts
            if len(digest) != 64:
                return None
            out[rel] = digest
    return out


def verify_repo(exp_dir):
    exp_dir = os.path.realpath(exp_dir)
    rc, so, _ = run_git(exp_dir, ["rev-parse", "--show-toplevel"])
    if rc != 0:
        return 1, "FAIL: not inside a git repository"
    repo_root = os.path.realpath(so.decode("utf-8").strip())
    exp_rel = os.path.relpath(exp_dir, repo_root).replace(os.sep, "/")
    prefix = "" if exp_rel == "." else exp_rel + "/"

    rc, so, _ = run_git(repo_root, ["status", "--porcelain"])
    if rc != 0:
        return 1, "FAIL: git status error"
    if so.strip():
        return 1, "FAIL: working tree or index is not clean"

    prereg_repo_path = prefix + "PREREG.md"
    rc, so, _ = run_git(repo_root, ["rev-list", "--reverse", "HEAD", "--", prereg_repo_path])
    if rc != 0:
        return 1, "FAIL: git rev-list error"
    prereg_commits = [line.strip() for line in so.decode("utf-8").splitlines() if line.strip()]
    if not prereg_commits:
        return 1, "FAIL: PREREG.md not committed"
    c1_sha = prereg_commits[0]

    ls_args = ["ls-tree", "-r", "--name-only", c1_sha]
    if exp_rel != ".":
        ls_args += ["--", exp_rel]
    rc, so, _ = run_git(repo_root, ls_args)
    if rc != 0:
        return 1, "FAIL: git ls-tree error on prereg commit"
    c1_repo_paths = [line.strip() for line in so.decode("utf-8").splitlines() if line.strip()]
    c1_rel_files = []
    for rp in c1_repo_paths:
        if prefix and rp.startswith(prefix):
            c1_rel_files.append(rp[len(prefix):])
        elif not prefix:
            c1_rel_files.append(rp)
    c1_set = set(c1_rel_files)

    for core in CORE_C1_FILES:
        if core not in c1_set:
            return 1, f"FAIL: core c1 file missing in prereg commit: {core}"

    for bad in FORBIDDEN_IN_C1:
        if bad in c1_set:
            return 1, f"FAIL: result file present in prereg commit: {bad}"

    rc, so, _ = run_git(repo_root, ["diff-tree", "--no-commit-id", "--name-only", "-r", "--root", c1_sha])
    if rc != 0:
        return 1, "FAIL: git diff-tree error on prereg commit"
    for rp in so.decode("utf-8").splitlines():
        rp = rp.strip()
        rel = rp[len(prefix):] if (prefix and rp.startswith(prefix)) else (rp if not prefix else None)
        if rel in FORBIDDEN_IN_C1:
            return 1, f"FAIL: prereg commit touched result file: {rel}"

    after_args = ["rev-list", "--reverse", f"{c1_sha}..HEAD"]
    if exp_rel != ".":
        after_args += ["--", exp_rel]
    rc, so, _ = run_git(repo_root, after_args)
    if rc != 0:
        return 1, "FAIL: git rev-list error after prereg commit"
    after_commits = [line.strip() for line in so.decode("utf-8").splitlines() if line.strip()]

    if not after_commits:
        for req in ("results.json", "RESULTS.md", "demo.out"):
            if os.path.exists(os.path.join(exp_dir, req)):
                return 1, f"FAIL: unexpected result file on disk before results commit: {req}"
        return 3, f"PENDING: prereg commit {c1_sha[:12]} present; results commit not yet recorded"

    for sha in after_commits:
        dt_args = ["diff-tree", "--no-commit-id", "--name-only", "-r", sha]
        if exp_rel != ".":
            dt_args += ["--", exp_rel]
        rc, so, _ = run_git(repo_root, dt_args)
        if rc != 0:
            return 1, f"FAIL: git diff-tree error on commit {sha[:12]}"
        for rp in so.decode("utf-8").splitlines():
            rp = rp.strip()
            if not rp:
                continue
            rel = rp[len(prefix):] if (prefix and rp.startswith(prefix)) else (rp if not prefix else None)
            if rel in c1_set:
                return 1, f"FAIL: commit {sha[:12]} modified pinned c1 file: {rel}"

    head_ls = ["ls-tree", "-r", "--name-only", "HEAD"]
    if exp_rel != ".":
        head_ls += ["--", exp_rel]
    rc, so, _ = run_git(repo_root, head_ls)
    if rc != 0:
        return 1, "FAIL: git ls-tree error on HEAD"
    head_rel = set()
    for rp in so.decode("utf-8").splitlines():
        rp = rp.strip()
        if prefix and rp.startswith(prefix):
            head_rel.add(rp[len(prefix):])
        elif not prefix:
            head_rel.add(rp)

    for req in RESULT_FILES:
        if req not in head_rel:
            return 1, f"FAIL: missing result artifact in HEAD: {req}"
        if not os.path.isfile(os.path.join(exp_dir, req)):
            return 1, f"FAIL: missing result artifact on disk: {req}"

    try:
        with open(os.path.join(exp_dir, "results.json"), "r", encoding="utf-8") as fh:
            results_data = json.load(fh)
    except Exception as exc:
        return 1, f"FAIL: cannot parse results.json: {exc}"

    pins = results_data.get("prereg_sha256_pins")
    if not isinstance(pins, dict):
        return 1, "FAIL: results.json missing prereg_sha256_pins dict"
    if set(pins.keys()) != c1_set:
        return 1, "FAIL: prereg_sha256_pins key set does not match c1 files"

    sums_map = parse_sums(os.path.join(exp_dir, "SHA256SUMS"))
    if sums_map is None:
        return 1, "FAIL: corrupt SHA256SUMS"

    for rel in sorted(c1_set):
        disk_path = os.path.join(exp_dir, rel)
        if not os.path.isfile(disk_path):
            return 1, f"FAIL: missing c1 file on disk: {rel}"
        disk_sha = sha256_file(disk_path)
        rc, blob, _ = run_git(repo_root, ["show", f"{c1_sha}:{prefix}{rel}"])
        if rc != 0:
            return 1, f"FAIL: cannot read {rel} from prereg commit {c1_sha[:12]}"
        git_sha = sha256_bytes(blob)
        pin_sha = pins.get(rel)
        sum_sha = sums_map.get(rel)
        if not (disk_sha == git_sha == pin_sha == sum_sha):
            return 1, f"FAIL: sha256 pin mismatch for {rel}"

    for rel, want_sha in sorted(sums_map.items()):
        disk_path = os.path.join(exp_dir, rel)
        if not os.path.isfile(disk_path):
            return 1, f"FAIL: SHA256SUMS entry missing on disk: {rel}"
        if sha256_file(disk_path) != want_sha:
            return 1, f"FAIL: SHA256SUMS digest mismatch for {rel}"

    return 0, f"OK: 2-commit order plus {len(c1_set)} prereg sha256 pins verified"


def main(argv):
    target = argv[0] if argv else os.path.dirname(os.path.realpath(__file__))
    code, msg = verify_repo(target)
    stream = sys.stdout if code in (0, 3) else sys.stderr
    stream.write(msg + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
