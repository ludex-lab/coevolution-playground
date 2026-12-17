"""Commit order, content and path check for the placebo-paired influence toy (stdlib only).

Checks, from git history only:
 1. every preregistration file (PREREG.md, SEEDS.json, generate.py, score.py, check.py) was first added in one
    and the same commit, the prereg commit;
 2. every result file (observations.jsonl, hidden_table.json, estimates.json, results.json, check.out, README.md)
    was first added in a later commit, and no result file is present in the prereg commit;
 3. every preregistration file has the same git blob at the prereg commit and in every later commit up to HEAD;
 4. path rule: in every later commit, every path inside this folder is a path present at the prereg commit or one of
    PATHS_AFTER_PREREG, compared with str.casefold. A path equal to a listed path only after case-folding, but not
    byte-exact, is a FAIL, and two paths in one commit that collide when case-folded are a FAIL. A path that was
    added and later removed is still a FAIL;
 5. the sha256 of check.py at the prereg commit is written in PREREG.md at the prereg commit.

Run from anywhere inside the repository clone:
  PYTHONSAFEPATH=1 python3 -B commit_order_check.py [--repo DIR]
Final line 'commit-order OK' (exit 0) or 'commit-order FAIL: ...' (exit 1).
Without git history (for example an extracted archive) it prints 'commit-order UNDECIDABLE' and exits 4.
"""
import hashlib, os, re, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(sys.argv[sys.argv.index("--repo") + 1]) if "--repo" in sys.argv else H

PREREG_FILES = ["PREREG.md", "SEEDS.json", "generate.py", "score.py", "check.py"]
RESULT_FILES = ["observations.jsonl", "hidden_table.json", "estimates.json", "results.json", "check.out", "README.md"]
PATHS_AFTER_PREREG = ["README.md", "SHA256SUMS", "check.out", "commit_order_check.py", "estimates.json",
                     "hidden_table.json", "observations.jsonl", "results.json", "test_commit_order.py", "test_toy.py"]

def git(*a):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, text=True)

def git_bytes(*a):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True)

top = git("rev-parse", "--show-toplevel")
ROOT = top.stdout.strip()
if top.returncode != 0:
    print("commit-order UNDECIDABLE: no git history here"); sys.exit(4)
prefix = git("rev-parse", "--show-prefix").stdout.strip()

def added_in(name):
    # follow the file from HEAD; the oldest commit on HEAD's history that added the path
    r = git("log", "--diff-filter=A", "--format=%H", "HEAD", "--", name)
    hs = [h for h in r.stdout.split() if h]
    return hs[-1] if hs else None

def is_ancestor(a, b):
    return git("merge-base", "--is-ancestor", a, b).returncode == 0

def blob_at(commit, name):
    r = git("rev-parse", "--verify", "-q", f"{commit}:{prefix + name}")
    return r.stdout.strip() if r.returncode == 0 else None

def bytes_at(commit, name):
    r = git_bytes("cat-file", "blob", f"{commit}:{prefix + name}")
    return r.stdout if r.returncode == 0 else None

def folder_paths(commit):
    r = subprocess.run(["git", "-C", ROOT, "ls-tree", "-r", "-z", "--name-only", commit], capture_output=True)
    out = []
    for raw in r.stdout.split(b"\0"):
        if not raw:
            continue
        p = raw.decode("utf-8", "surrogateescape")
        if prefix:
            if not p.startswith(prefix):
                continue
            p = p[len(prefix):]
        out.append(p)
    return out

fails = []
pre = {}
for f in PREREG_FILES:
    pre[f] = added_in(f)
    if pre[f] is None:
        fails.append("prereg file not found in history: " + f)
    print(f"prereg-commit {f} {pre[f]}")
res = {}
for f in RESULT_FILES:
    res[f] = added_in(f)
    if res[f] is None:
        fails.append("result file not found in history: " + f)
    print(f"result-commit {f} {res[f]}")
for pf, pc in pre.items():
    for rf, rc in res.items():
        if pc is None or rc is None:
            continue
        if pc == rc:
            fails.append(f"{pf} and {rf} were added in the same commit {pc[:12]}")
        elif not is_ancestor(pc, rc):
            fails.append(f"{pf} commit {pc[:12]} is not an ancestor of {rf} commit {rc[:12]}")
prereg_commits = set(c for c in pre.values() if c)
if len(prereg_commits) > 1:
    fails.append("prereg files were first added in different commits: " + " ".join(sorted(c[:12] for c in prereg_commits)))
for pc in sorted(prereg_commits):
    for rf in RESULT_FILES:
        if blob_at(pc, rf) is not None:
            fails.append(f"result file {rf} is present in prereg commit {pc[:12]}")
    later = [c for c in git("rev-list", "--ancestry-path", f"{pc}..HEAD").stdout.split() if c]
    print(f"content-check prereg-commit {pc[:12]} later-commits {len(later)}")
    for f in PREREG_FILES:
        base_blob = blob_at(pc, f)
        if base_blob is None:
            fails.append(f"{f} is not present in prereg commit {pc[:12]}")
            continue
        changed = [c for c in later if blob_at(c, f) != base_blob]
        print(f"content {f} blob {base_blob[:12]} {'unchanged' if not changed else 'CHANGED in ' + ' '.join(c[:12] for c in changed)}")
        for c in changed:
            fails.append(f"{f} content differs from prereg commit {pc[:12]} in later commit {c[:12]}")

    expected = set(folder_paths(pc)) | set(PATHS_AFTER_PREREG)
    folded = {}
    for e in sorted(expected):
        folded.setdefault(e.casefold(), set()).add(e)
    extra_seen = 0
    for c in later:
        paths = folder_paths(c)
        by_fold = {}
        for p in paths:
            by_fold.setdefault(p.casefold(), []).append(p)
        for k, group in sorted(by_fold.items()):
            if len(group) > 1:
                fails.append(f"paths collide when case-folded in commit {c[:12]}: " + " ".join(sorted(group)))
        for p in sorted(paths):
            if p in expected:
                continue
            extra_seen += 1
            if p.casefold() in folded:
                fails.append(f"path {p} in commit {c[:12]} is a case-only variant of listed path " + " ".join(sorted(folded[p.casefold()])))
            else:
                fails.append(f"path {p} in commit {c[:12]} is not a prereg-commit path and not in the expected-path list")
    print(f"path-check prereg-commit {pc[:12]} expected-paths {len(expected)} unlisted-path-occurrences {extra_seen}")

    prereg = bytes_at(pc, "PREREG.md")
    chk = bytes_at(pc, "check.py")
    if prereg is None or chk is None:
        fails.append(f"PREREG.md or check.py missing at prereg commit {pc[:12]}")
    else:
        want = hashlib.sha256(chk).hexdigest()
        pins = dict(re.findall(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \|$", prereg.decode("utf-8", "replace"), re.M))
        ok = pins.get("check.py") == want
        print(f"pin-check check.py sha256 at prereg commit {want[:12]} {'written in PREREG.md' if ok else 'NOT written in PREREG.md'}")
        if not ok:
            fails.append("PREREG.md at the prereg commit does not carry the sha256 of check.py at that commit")

if fails:
    for f in fails:
        print("commit-order FAIL: " + f)
    sys.exit(1)
print("commit-order OK")
