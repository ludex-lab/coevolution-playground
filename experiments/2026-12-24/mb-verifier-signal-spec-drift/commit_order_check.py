"""Commit-order and pinned-file check for mb-verifier-signal-spec-drift (v3 addendum).

Checks:
1. v1 order: the commit adding PREREG.md precedes the commit adding results.json.
2. Working tree & index cleanliness: PREREG.md and all pinned files have zero uncommitted edits.
3. Results presence: results.json, SHA256SUMS and RESULTS.md exist in HEAD and on disk.
4. Latest prereg commit strictly precedes latest results commit, and touched no results file.
5. Every commit after the latest prereg commit up to HEAD leaves every pinned file untouched
   (checking each commit one by one, catching modify-then-revert tampering).
6. Every pinned file on disk matches its PREREG.md hash pin and its blob at the latest prereg commit.

Usage: python3 -I -B commit_order_check.py [REPO_DIR]
Exit 0 when all checks hold; exit 1 on integrity or order failure; exit 3 when the latest
prereg commit is not yet followed by a results commit.
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SLUG = "mb-verifier-signal-spec-drift"
PINNED = (
    "sim.py",
    "run_experiment.py",
    "test_experiment.py",
    "mutate_check.py",
    "commit_order_check.py",
    "calibrate.py",
    "CALIBRATION.md",
)
PIN_RE = re.compile(r"^- \x60([^\x60]+)\x60 (?:sha256|digest) \x60([0-9a-f]{64})\x60", re.M)


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo)] + list(args), capture_output=True)
    return r.returncode, r.stdout.decode("utf-8", "replace").strip()


def history(top, head, path):
    """Commits reachable from head that touch path, newest first."""
    _, out = git(top, "log", "--format=%H", head, "--", path)
    return [x for x in out.splitlines() if x]


def touched(top, commit):
    _, out = git(top, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", commit)
    return set(x for x in out.splitlines() if x)


def has_uncommitted_edits(top, rel_path):
    """Return True if rel_path has staged or unstaged edits relative to HEAD."""
    _, wt = git(top, "diff", "--name-only", "--", rel_path)
    if wt:
        return True
    _, idx = git(top, "diff", "--cached", "--name-only", "--", rel_path)
    if idx:
        return True
    return False


def main(argv):
    repo = Path(argv[0]).resolve() if argv else HERE
    rc, top = git(repo, "rev-parse", "--show-toplevel")
    if rc != 0:
        print("FAIL: not a git repository")
        return 1
    top = Path(top)
    _, head = git(top, "rev-parse", "HEAD")
    _, files_out = git(top, "ls-tree", "-r", "--name-only", head)
    head_files = set(files_out.splitlines())
    pres = [f for f in head_files if f.endswith(SLUG + "/PREREG.md")]
    if len(pres) != 1:
        print("FAIL: PREREG.md for %s found %d times in HEAD" % (SLUG, len(pres)))
        return 1
    pre = pres[0]
    folder = pre[: -len("PREREG.md")]
    res_files = [folder + n for n in ("results.json", "SHA256SUMS", "RESULTS.md")]
    pinned_paths = [folder + n for n in PINNED]
    pinned_set = set(pinned_paths)

    if has_uncommitted_edits(top, pre):
        print("FAIL: PREREG.md has uncommitted edits in working tree or index")
        return 1
    dirty_pins = [n for n in PINNED if has_uncommitted_edits(top, folder + n)]
    if dirty_pins:
        print("FAIL: pinned file(s) have uncommitted edits: %s" % ", ".join(dirty_pins))
        return 1

    _, added_pre_out = git(top, "log", "--diff-filter=A", "--format=%H", head, "--", pre)
    _, added_res_out = git(top, "log", "--diff-filter=A", "--format=%H", head, "--", res_files[0])
    added_pre = [x for x in added_pre_out.splitlines() if x]
    added_res = [x for x in added_res_out.splitlines() if x]
    if len(added_pre) != 1:
        print("FAIL: PREREG.md add commits: %d (want 1)" % len(added_pre))
        return 1
    if not added_res:
        print("PENDING: results.json not committed yet")
        return 3
    if len(added_res) != 1:
        print("FAIL: results.json add commits: %d (want 1)" % len(added_res))
        return 1
    if added_pre[0] == added_res[0]:
        print("FAIL: PREREG.md and results.json added in the same commit")
        return 1
    rc, _ = git(top, "merge-base", "--is-ancestor", added_pre[0], added_res[0])
    if rc != 0:
        print("FAIL: v1 prereg commit is not an ancestor of the v1 results commit")
        return 1

    missing_head = [f for f in res_files if f not in head_files]
    if missing_head:
        print("FAIL: results file(s) missing from HEAD (deleted after results commit): %s" % ", ".join(missing_head))
        return 1
    missing_disk = [f for f in res_files if not (top / f).is_file()]
    if missing_disk:
        print("FAIL: results file(s) missing from working tree: %s" % ", ".join(missing_disk))
        return 1

    pre_hist = history(top, head, pre)
    latest_pre = pre_hist[0]
    res_hist = []
    for f in res_files:
        res_hist.extend(history(top, head, f))
    if not res_hist:
        print("PENDING: no results commit yet")
        return 3
    _, order_out = git(top, "rev-list", head)
    order = order_out.splitlines()
    latest_res = min(set(res_hist), key=order.index)
    if latest_pre == added_pre[0]:
        print("PENDING: addendum prereg commit not present yet (PREREG.md touched only by its add commit)")
        return 3
    if latest_pre == latest_res:
        print("FAIL: latest prereg commit %s also modified results files" % latest_pre[:10])
        return 1
    rc, _ = git(top, "merge-base", "--is-ancestor", latest_pre, latest_res)
    if rc != 0:
        print("PENDING: latest prereg commit %s is not followed by a results commit (latest results commit is %s)" % (
            latest_pre[:10], latest_res[:10]))
        return 3

    pre_touched = touched(top, latest_pre)
    bad_pre = sorted(set(res_files) & pre_touched)
    if bad_pre:
        print("FAIL: latest prereg commit %s also touched results files: %s" % (
            latest_pre[:10], ", ".join(bad_pre)))
        return 1

    _, after_out = git(top, "rev-list", "%s..%s" % (latest_pre, head))
    commits_after = [c for c in after_out.splitlines() if c]
    pre_blobs = {}
    for p in pinned_paths:
        rc_b, blob = git(top, "rev-parse", "%s:%s" % (latest_pre, p))
        if rc_b != 0:
            print("FAIL: pinned file %s missing in latest prereg commit %s" % (p, latest_pre[:10]))
            return 1
        pre_blobs[p] = blob

    for c in commits_after:
        c_touched = touched(top, c)
        hit = sorted(pinned_set & c_touched)
        if hit:
            print("FAIL: pinned file(s) modified in commit %s after latest prereg commit %s: %s" % (
                c[:10], latest_pre[:10], ", ".join(hit)))
            return 1
        for p in pinned_paths:
            rc_c, blob_c = git(top, "rev-parse", "%s:%s" % (c, p))
            if rc_c != 0 or blob_c != pre_blobs[p]:
                print("FAIL: pinned file %s changed blob in commit %s after latest prereg commit %s" % (
                    p, c[:10], latest_pre[:10]))
                return 1

    prereg_now = (top / pre).read_text(encoding="utf-8")
    pins = dict(PIN_RE.findall(prereg_now + "\n"))
    missing = [n for n in PINNED if n not in pins]
    if missing:
        print("FAIL: PREREG.md has no pin for: %s" % ", ".join(missing))
        return 1
    bad = []
    for name in PINNED:
        rel = folder + name
        path = top / rel
        if not path.is_file():
            bad.append(name + " (missing)")
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != pins[name]:
            bad.append(name)
            continue
        _, blob_now = git(top, "hash-object", str(path))
        if pre_blobs[rel] != blob_now:
            bad.append(name)
    if bad:
        print("FAIL: pinned files differ from PREREG.md pins: %s" % ", ".join(bad))
        return 1

    print("OK: v1 prereg %s precedes v1 results %s; latest prereg %s strictly precedes latest results %s; "
          "all %d results files present; %d commits after latest prereg checked with 0 pinned-file changes; "
          "%d pinned files unchanged and matching PREREG.md pins"
          % (added_pre[0][:10], added_res[0][:10], latest_pre[:10], latest_res[:10],
             len(res_files), len(commits_after), len(PINNED)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
