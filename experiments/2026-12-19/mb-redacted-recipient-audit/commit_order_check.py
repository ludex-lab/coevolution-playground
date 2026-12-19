"""Verify prereg-before-results commit order in a git repository.

Usage: python3 -B commit_order_check.py REPO [EXP_PATH]

EXP_PATH defaults to experiments/2026-12-19/mb-redacted-recipient-audit.
Checks:
1. The commit that added EXP_PATH/PREREG.md (the prereg commit) and the commit that added
   EXP_PATH/results.json (the results commit) are found, and there is exactly one adding
   commit for each when following full history.
2. The prereg commit is an ancestor of the results commit and is not the same commit.
3. The prereg commit comes strictly before the results commit in topological order.
4. PREREG.md and every pinned file listed in PINNED are byte-identical in the prereg commit,
   the results commit, and the repository HEAD.
Exit code 0 when all checks hold, 1 otherwise.
"""
import subprocess
import sys

DEFAULT_EXP = "experiments/2026-12-19/mb-redacted-recipient-audit"
PINNED = (
    "PREREG.md",
    "gen_logs.py",
    "auditors.py",
    "evaluate.py",
    "audit_prerun.py",
    "run_experiment.py",
    "check.py",
    "commit_order_check.py",
)


def git(repo, *args):
    p = subprocess.run(["git", "-C", repo] + list(args), capture_output=True)
    return p.returncode, p.stdout.decode("utf-8", "replace").strip()


def adding_commits(repo, path):
    code, out = git(repo, "log", "--full-history", "--format=%H", "--diff-filter=A", "HEAD", "--", path)
    if code != 0:
        return []
    return [line for line in out.splitlines() if line]


def blob(repo, commit, path):
    code, out = git(repo, "rev-parse", "--verify", "--quiet", "%s:%s" % (commit, path))
    return out if code == 0 else None


def check(repo, exp):
    problems = []
    pre = adding_commits(repo, exp + "/PREREG.md")
    res = adding_commits(repo, exp + "/results.json")
    if len(pre) != 1:
        problems.append("expected exactly one commit adding PREREG.md, found %d" % len(pre))
    if len(res) != 1:
        problems.append("expected exactly one commit adding results.json, found %d" % len(res))
    if problems:
        return problems, None, None
    pc, rc = pre[0], res[0]
    if pc == rc:
        problems.append("PREREG.md and results.json were added in the same commit")
    code, _ = git(repo, "merge-base", "--is-ancestor", pc, rc)
    if code != 0:
        problems.append("prereg commit is not an ancestor of results commit")
    code, out = git(repo, "rev-list", "--topo-order", "HEAD")
    order = out.splitlines()
    if pc not in order or rc not in order:
        problems.append("prereg or results commit not reachable from HEAD")
    elif order.index(pc) <= order.index(rc):
        problems.append("prereg commit is not strictly earlier than results commit in topo order")
    _, head = git(repo, "rev-parse", "HEAD")
    for name in PINNED:
        path = exp + "/" + name
        b_pre = blob(repo, pc, path)
        b_res = blob(repo, rc, path)
        b_head = blob(repo, head, path)
        if b_pre is None:
            problems.append("pinned file missing in prereg commit: %s" % name)
        elif not (b_pre == b_res == b_head):
            problems.append("pinned file changed after prereg commit: %s" % name)
    return problems, pc, rc


def main(argv):
    if len(argv) not in (2, 3):
        print("usage: commit_order_check.py REPO [EXP_PATH]")
        return 2
    repo = argv[1]
    exp = argv[2] if len(argv) == 3 else DEFAULT_EXP
    problems, pc, rc = check(repo, exp)
    if pc:
        print("prereg commit: %s" % pc)
    if rc:
        print("results commit: %s" % rc)
    for p in problems:
        print("PROBLEM: %s" % p)
    if problems:
        return 1
    print("commit order ok: prereg commit precedes results commit and pinned files are unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
