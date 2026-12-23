"""Commit-order check for W62: PREREG.md must be added in an earlier commit than results_main.out, and
PREREG.md must be unchanged between those commits.
Usage: python3 -I -B commit_order_check.py [REPO_DIR]   (default: the git repository containing this file).
Exit 0 when the order holds; exit 1 otherwise; exit 3 when results_main.out is not committed yet."""
import os, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.realpath(__file__))

def git(repo, *args):
    r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True)
    return r.returncode, r.stdout.decode().strip()

def main(argv):
    repo = argv[0] if argv else H
    rc, top = git(repo, "rev-parse", "--show-toplevel")
    if rc != 0:
        print("not a git repository"); return 1
    rel = os.path.relpath(H, top) if not argv else None
    def path(name):
        if rel is None:
            rc, files = git(top, "ls-files", "--", "*/w62-empty-handoff-open-items/" + name, "w62-empty-handoff-open-items/" + name)
            return files.splitlines()[0] if files else None
        return os.path.join(rel, name)
    pre, res = path("PREREG.md"), path("results_main.out")
    if pre is None:
        print("PREREG.md not found in the repository"); return 1
    _, c_pre = git(top, "log", "--diff-filter=A", "--format=%H", "--", pre)
    c_pre = c_pre.splitlines()
    if len(c_pre) != 1:
        print(f"PREREG.md add commits: {len(c_pre)} (want 1)"); return 1
    _, c_res = git(top, "log", "--diff-filter=A", "--format=%H", "--", res) if res else (0, "")
    c_res = c_res.splitlines()
    if res is None or len(c_res) == 0:
        print("results_main.out not committed yet"); return 3
    if len(c_res) != 1:
        print(f"results_main.out add commits: {len(c_res)} (want 1)"); return 1
    p, q = c_pre[0], c_res[0]
    if p == q:
        print(f"FAIL: PREREG.md and results_main.out added in the same commit {p[:10]}"); return 1
    rc, _ = git(top, "merge-base", "--is-ancestor", p, q)
    if rc != 0:
        print(f"FAIL: PREREG.md commit {p[:10]} is not an ancestor of results commit {q[:10]}"); return 1
    rc, diff = git(top, "diff", "--name-only", p, q, "--", pre)
    if diff:
        print(f"FAIL: PREREG.md changed between {p[:10]} and {q[:10]}"); return 1
    _, blob = git(top, "rev-parse", f"{p}:{pre}")
    print(f"OK: PREREG.md added in {p} (blob {blob}); results_main.out added in later commit {q}; PREREG.md unchanged between them")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
