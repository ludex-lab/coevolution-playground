"""W59 D05: git commit order, content and path check (stdlib).

Checks that the preregistration files and the pinned code were added in an earlier commit than every
result file, and that their CONTENT (git blob) at the prereg commit is unchanged in every later commit
on the path to HEAD, including every commit that added or changed a result file.
Compared files: H1-PREREG-v2.md, h1_prereg_v2_stamp.txt, H1-PREREG.md, prototype_h1_prereg_stamp.txt,
h1.py, anchor.py. A later change to any of them, or a deletion, is a FAIL.

Path rule (expected-path list): in every later commit, every path inside this folder must be either a
path that exists at the prereg commit, or one of the paths written literally in PATHS_AFTER_PREREG
below. Any other path is a FAIL, including a path that was added and later removed. Paths are compared
case-folded (str.casefold): a path that equals an expected path only after case-folding, but is not
byte-exact, is a FAIL, and two paths in one commit that collide when case-folded are a FAIL.

Rerun header rule: lines 1-2 of h1_rerun_v2.out at HEAD must name the pinned preregistration
H1-PREREG-v2.md and carry the sha256 of that file, of h1.py and of anchor.py as they are at the
prereg commit.

Run from anywhere inside the repository clone:
  PYTHONSAFEPATH=1 python3 -B commit_order_check.py [--repo DIR]
Prints one line per checked file and a final line 'D05 commit-order OK' (exit 0) or 'D05 commit-order FAIL: ...' (exit 1).
Without git history (for example an extracted archive) it prints 'D05 commit-order UNDECIDABLE' and exits 4.
"""
import hashlib, os, subprocess, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(sys.argv[sys.argv.index("--repo") + 1]) if "--repo" in sys.argv else H

PREREG_FILES = ["H1-PREREG-v2.md", "h1_prereg_v2_stamp.txt", "H1-PREREG.md", "prototype_h1_prereg_stamp.txt", "h1.py", "anchor.py"]
RESULT_FILES = ["prototype_h1.out", "h1_rerun_v2.out", "check.out", "mutants.out", "README.md"]
# Paths added to this folder after the prereg commit (commits 2, 3 and 4 of the branch). Nothing broader.
PATHS_AFTER_PREREG = ["README.md", "check.out", "h1_rerun_v2.out", "mutants.out", "prototype_h1.out", "test_commit_order.py"]
PINNED_PREREG = "H1-PREREG-v2.md"

def git(*a):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, text=True)

def git_bytes(*a):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True)

top = git("rev-parse", "--show-toplevel")
ROOT = top.stdout.strip()
if top.returncode != 0:
    print("D05 commit-order UNDECIDABLE: no git history here"); sys.exit(4)
prefix = git("rev-parse", "--show-prefix").stdout.strip()   # folder path from the repo root

def added_in(name):
    r = git("log", "--diff-filter=A", "--format=%H", "HEAD", "--", name)
    hs = [h for h in r.stdout.split() if h]
    return hs[-1] if hs else None   # the oldest commit that added the path

def is_ancestor(a, b):
    return git("merge-base", "--is-ancestor", a, b).returncode == 0

def blob_at(commit, name):
    r = git("rev-parse", "--verify", "-q", f"{commit}:{prefix + name}")
    return r.stdout.strip() if r.returncode == 0 else None

def bytes_at(commit, name):
    r = git_bytes("cat-file", "blob", f"{commit}:{prefix + name}")
    return r.stdout if r.returncode == 0 else None

def folder_paths(commit):
    """Every path inside this folder at the commit, relative to the folder."""
    r = subprocess.run(["git", "-C", ROOT, "ls-tree", "-r", "-z", "--name-only", commit], capture_output=True)
    out = []
    for raw in r.stdout.split(b"\0"):
        if not raw: continue
        p = raw.decode("utf-8", "surrogateescape")
        if prefix:
            if not p.startswith(prefix): continue
            p = p[len(prefix):]
        out.append(p)
    return out

fails = []
pre = {}
for f in PREREG_FILES:
    c = added_in(f)
    pre[f] = c
    if c is None: fails.append("prereg/code file not found in history: " + f)
    print(f"prereg-commit {f} {c}")
res = {}
for f in RESULT_FILES:
    c = added_in(f)
    res[f] = c
    if c is None: fails.append("result file not found in history: " + f)
    print(f"result-commit {f} {c}")
for pf, pc in pre.items():
    for rf, rc in res.items():
        if pc is None or rc is None: continue
        if pc == rc: fails.append(f"{pf} and {rf} were added in the same commit {pc[:12]}")
        elif not is_ancestor(pc, rc): fails.append(f"{pf} commit {pc[:12]} is not an ancestor of {rf} commit {rc[:12]}")
# the prereg commit itself must not contain any result file
for pc in set(c for c in pre.values() if c):
    for rf in RESULT_FILES:
        if blob_at(pc, rf) is not None:
            fails.append(f"result file {rf} is present in prereg commit {pc[:12]}")

# content check: every prereg/code file must have the same blob in every later commit up to HEAD
prereg_commits = set(c for c in pre.values() if c)
if len(prereg_commits) > 1:
    fails.append("prereg and code files were first added in different commits: " + " ".join(sorted(c[:12] for c in prereg_commits)))
for pc in sorted(prereg_commits):
    later = [c for c in git("rev-list", "--ancestry-path", f"{pc}..HEAD").stdout.split() if c]
    print(f"content-check prereg-commit {pc[:12]} later-commits {len(later)}")
    for f in PREREG_FILES:
        base_blob = blob_at(pc, f)
        if base_blob is None:
            fails.append(f"{f} is not present in prereg commit {pc[:12]}")
            continue
        changed = [c for c in later if blob_at(c, f) != base_blob]
        state = "unchanged" if not changed else "CHANGED in " + " ".join(c[:12] for c in changed)
        print(f"content {f} blob {base_blob[:12]} {state}")
        for c in changed:
            fails.append(f"{f} content differs from prereg commit {pc[:12]} in later commit {c[:12]}")

    # path rule: after the prereg commit only prereg-commit paths and PATHS_AFTER_PREREG may appear
    expected = set(folder_paths(pc)) | set(PATHS_AFTER_PREREG)
    folded = {}
    for e in sorted(expected): folded.setdefault(e.casefold(), set()).add(e)
    extra_seen = 0
    for c in later:
        paths = folder_paths(c)
        by_fold = {}
        for p in paths: by_fold.setdefault(p.casefold(), []).append(p)
        for k, group in sorted(by_fold.items()):
            if len(group) > 1:
                fails.append(f"paths collide when case-folded in commit {c[:12]}: " + " ".join(sorted(group)))
        for p in sorted(paths):
            if p in expected: continue
            extra_seen += 1
            if p.casefold() in folded:
                fails.append(f"path {p} in commit {c[:12]} is a case-only variant of expected path " + " ".join(sorted(folded[p.casefold()])))
            else:
                fails.append(f"path {p} in commit {c[:12]} is not a prereg-commit path and not in the expected-path list")
    print(f"path-check prereg-commit {pc[:12]} expected-paths {len(expected)} unlisted-path-occurrences {extra_seen}")

    # rerun header rule
    head = git("rev-parse", "HEAD").stdout.strip()
    out = bytes_at(head, "h1_rerun_v2.out")
    pins = {}
    for f in (PINNED_PREREG, "h1.py", "anchor.py"):
        b = bytes_at(pc, f)
        pins[f] = hashlib.sha256(b).hexdigest() if b is not None else None
    if out is None:
        fails.append("h1_rerun_v2.out is not present at HEAD")
    elif None in pins.values():
        fails.append(f"pinned prereg or code missing at prereg commit {pc[:12]}")
    else:
        lines = out.decode("utf-8", "replace").split("\n")
        want1 = f"prereg: read {PINNED_PREREG} sha256={pins[PINNED_PREREG]} (matches stamp)"
        want2 = f"code: h1.py sha256={pins['h1.py']} anchor.py sha256={pins['anchor.py']} (both match prereg)"
        got1 = lines[0] if len(lines) > 0 else ""
        got2 = lines[1] if len(lines) > 1 else ""
        ok1, ok2 = got1 == want1, got2 == want2
        print(f"rerun-header line1 {'matches' if ok1 else 'MISMATCH'} line2 {'matches' if ok2 else 'MISMATCH'}")
        if not ok1: fails.append(f"h1_rerun_v2.out line 1 does not name the pinned prereg {PINNED_PREREG} with its pinned sha256: {got1[:120]}")
        if not ok2: fails.append(f"h1_rerun_v2.out line 2 does not carry the pinned h1.py and anchor.py sha256: {got2[:160]}")

if fails:
    for f in fails: print("D05 commit-order FAIL: " + f)
    sys.exit(1)
print("D05 commit-order OK")
