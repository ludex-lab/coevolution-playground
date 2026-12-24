"""Commit-order check for w63-best-of-n-verifier-mirage (stdlib, read-only git queries).

Proves that the prereg commit (the commit that adds PREREG.md) contains no results files, and that
the results commit (the commit that adds results.json) is a later commit that leaves every file of
the prereg commit unchanged.

Checks:
1. PREREG.md is added by exactly one commit, the prereg commit.
2. The prereg commit tree holds no results file (results.json, SHA256SUMS, RESULTS.md, README.md,
   results.out) in the experiment folder.
3. The prereg commit does not touch the day README experiments/2026-12-24/README.md.
4. PREREG.md lists a sha256 pin for every other file of the experiment folder in the prereg commit,
   and every listed pin matches that file's bytes in the prereg commit.
5. results.json is added by exactly one commit, the results commit, a descendant of the prereg commit
   and distinct from it.
6. Every commit after the prereg commit up to HEAD leaves every experiment file of the prereg commit
   unchanged, checked commit by commit (so a change that is later reverted is still found).
7. PREREG.md and the pinned files on disk and in the index have no uncommitted edits, and their bytes
   on disk equal the prereg commit bytes.

Usage: python3 -I -B commit_order_check.py [REPO_DIR]
Exit 0: all checks hold. Exit 1: an order or integrity check failed. Exit 3: the prereg commit is
present and clean, but no results commit follows it yet.
"""
import hashlib
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.realpath(__file__))
SLUG = "w63-best-of-n-verifier-mirage"
RESULTS = ("results.json", "SHA256SUMS", "RESULTS.md", "README.md", "results.out")
DAY_README_TAIL = "experiments/2026-12-24/README.md"
PIN_RE = re.compile(r"^- `([^`]+)` sha256 `([0-9a-f]{64})`$", re.M)


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True)
    return r.returncode, r.stdout


def text(b):
    return b.decode("utf-8", "replace").strip()


def tree_files(top, commit, folder):
    rc, out = git(top, "ls-tree", "-r", "--name-only", commit, "--", folder)
    return sorted(x for x in text(out).splitlines() if x) if rc == 0 else []


def blob(top, commit, path):
    rc, out = git(top, "show", "%s:%s" % (commit, path))
    return out if rc == 0 else None


def touched(top, commit):
    _, out = git(top, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", commit)
    return set(x for x in text(out).splitlines() if x)


def dirty(top, path):
    for extra in ([], ["--cached"]):
        _, out = git(top, "diff", *(extra + ["--name-only", "--", path]))
        if text(out):
            return True
    _, out = git(top, "ls-files", "--others", "--exclude-standard", "--", path)
    return False


def fail(msg):
    print("FAIL: " + msg)
    return 1


def main(argv):
    repo = os.path.realpath(argv[0]) if argv else HERE
    rc, out = git(repo, "rev-parse", "--show-toplevel")
    if rc != 0:
        return fail("not a git repository")
    top = text(out)
    _, out = git(top, "rev-parse", "HEAD")
    head = text(out)
    rel = os.path.relpath(HERE, top).replace(os.sep, "/")
    if rel == "." or rel.startswith(".."):
        # Script copied elsewhere: locate the folder by its PREREG.md.
        hits = [p for p in tree_files(top, head, ".") if p.endswith(SLUG + "/PREREG.md")]
        if len(hits) != 1:
            return fail("PREREG.md for %s found %d times in HEAD" % (SLUG, len(hits)))
        folder = hits[0][: -len("PREREG.md")]
    else:
        folder = rel + "/"
    pre_path = folder + "PREREG.md"

    _, out = git(top, "log", "--diff-filter=A", "--format=%H", head, "--", pre_path)
    added_pre = [x for x in text(out).splitlines() if x]
    if len(added_pre) != 1:
        return fail("PREREG.md add commits: %d (want 1)" % len(added_pre))
    pre = added_pre[0]

    pre_files = tree_files(top, pre, folder)
    if pre_path not in pre_files:
        return fail("PREREG.md missing from the prereg commit tree")
    bad = [p for p in pre_files if p[len(folder):] in RESULTS]
    if bad:
        return fail("results file(s) present in prereg commit %s: %s" % (pre[:10], ", ".join(bad)))
    day = [p for p in touched(top, pre) if p.endswith(DAY_README_TAIL) and not p.startswith(folder)]
    if day:
        return fail("prereg commit %s touches the day README: %s" % (pre[:10], ", ".join(day)))

    prereg_bytes = blob(top, pre, pre_path)
    pins = dict(PIN_RE.findall(prereg_bytes.decode("utf-8", "replace")))
    expected = [p[len(folder):] for p in pre_files if p != pre_path]
    missing = [n for n in expected if n not in pins]
    if missing:
        return fail("PREREG.md has no sha256 pin for: %s" % ", ".join(missing))
    wrong = []
    for n in expected:
        if hashlib.sha256(blob(top, pre, folder + n)).hexdigest() != pins[n]:
            wrong.append(n)
    if wrong:
        return fail("prereg commit files differ from PREREG.md pins: %s" % ", ".join(wrong))

    for n in ["PREREG.md"] + expected:
        p = folder + n
        if dirty(top, p):
            return fail("pinned prereg file %s has uncommitted edits" % p)
        disk = os.path.join(top, p)
        if not os.path.isfile(disk):
            return fail("pinned prereg file %s missing on disk" % p)
        with open(disk, "rb") as fh:
            if fh.read() != blob(top, pre, p):
                return fail("pinned prereg file %s on disk differs from prereg commit %s" % (p, pre[:10]))

    _, out = git(top, "log", "--diff-filter=A", "--format=%H", head, "--", folder + "results.json")
    added_res = [x for x in text(out).splitlines() if x]
    if not added_res:
        print("PENDING: prereg commit %s holds %d experiment files and no results files; results.json not committed yet"
              % (pre[:10], len(pre_files)))
        return 3
    if len(added_res) != 1:
        return fail("results.json add commits: %d (want 1)" % len(added_res))
    res = added_res[0]
    if res == pre:
        return fail("PREREG.md and results.json added in the same commit")
    rc, _ = git(top, "merge-base", "--is-ancestor", pre, res)
    if rc != 0:
        return fail("prereg commit %s is not an ancestor of results commit %s" % (pre[:10], res[:10]))

    pinned = set(pre_files)
    _, out = git(top, "rev-list", "%s..%s" % (pre, head))
    after = [c for c in text(out).splitlines() if c]
    for c in after:
        hit = sorted(pinned & touched(top, c))
        if hit:
            return fail("pinned prereg file(s) modified in commit %s after prereg commit %s: %s"
                        % (c[:10], pre[:10], ", ".join(hit)))
        for p in pre_files:
            if blob(top, c, p) != blob(top, pre, p):
                return fail("pinned prereg file %s differs in commit %s from prereg commit %s" % (p, c[:10], pre[:10]))
    head_files = set(tree_files(top, head, folder))
    gone = [n for n in RESULTS[:4] if folder + n not in head_files]
    if gone:
        return fail("results file(s) missing from HEAD: %s" % ", ".join(gone))
    print("OK: prereg commit %s holds %d experiment files, no results files, all %d pins match; results commit %s "
          "follows it; %d later commit(s) checked with 0 pinned-file changes"
          % (pre[:10], len(pre_files), len(expected), res[:10], len(after)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
