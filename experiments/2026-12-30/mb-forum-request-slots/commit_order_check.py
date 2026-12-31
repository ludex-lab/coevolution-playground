"""Check commit order and result integrity without git.

Commit-1 state (no result artifacts): exit 3 when the PREREG digest matches.
Commit-2 state: exit 0 only when the pinned PREREG digest matches, the
generated artifacts equal a deterministic rerun, SHA256SUMS is exact, and the
day README holds this experiment's row exactly once, has no conflict markers,
and ends with the footer exactly once.
"""
import hashlib
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

PREREG_DIGEST = "8df105a26c95c65e2154661f1db557248d5eb00b51b27436c95c105613134e74"
GENERATED = ("results.json", "RESULTS.md", "calibration.json", "audit.json", "README.md")
CODE = ("PREREG.md", "sim.py", "run.py", "test_forum.py", "commit_order_check.py")
FOOTER = "Do not merge experiment PRs without Ork review."
ROW_PREFIX = "| [mb-forum-request-slots](mb-forum-request-slots/) |"
MARKERS = ("<" * 7, ">" * 7, "=" * 7)


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def fail(msg):
    sys.stdout.write("FAIL: %s\n" % msg)
    return 1


def present(name):
    return os.path.exists(os.path.join(HERE, name))


def check_sums():
    sums_path = os.path.join(HERE, "SHA256SUMS")
    entries = {}
    with open(sums_path, encoding="utf-8") as fh:
        for line in fh.read().splitlines():
            if not line.strip():
                return "empty line in SHA256SUMS"
            digest, sep, name = line.partition("  ")
            if not sep or not name:
                return "bad line in SHA256SUMS"
            if name in entries:
                return "duplicate entry " + name
            entries[name] = digest
    actual = set()
    for name in os.listdir(HERE):
        full = os.path.join(HERE, name)
        if os.path.isdir(full):
            return "unexpected folder " + name
        if name != "SHA256SUMS":
            actual.add(name)
    if set(entries) != actual:
        return "SHA256SUMS entries differ from folder files"
    for name, digest in entries.items():
        if sha(os.path.join(HERE, name)) != digest:
            return "digest mismatch for " + name
    expected = set(CODE) | set(GENERATED)
    if actual != expected:
        return "folder files differ from the expected set"
    return None


def check_day(row):
    day = os.path.join(os.path.dirname(HERE), "README.md")
    if not os.path.isfile(day):
        return "day README missing"
    with open(day, encoding="utf-8") as fh:
        text = fh.read()
    for m in MARKERS:
        if m in text:
            return "conflict marker in day README"
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    if not lines or lines[-1] != FOOTER:
        return "footer is not the last line"
    if sum(1 for ln in lines if ln.strip() == FOOTER) != 1 or text.count(FOOTER) != 1:
        return "footer count is not one"
    rows = [ln for ln in lines if ln.startswith(ROW_PREFIX)]
    if len(rows) != 1:
        return "experiment row count is not one"
    if rows[0] != row:
        return "experiment row differs from rerun"
    if not text.endswith("\n"):
        return "day README lacks trailing newline"
    return None


def main():
    if not present("PREREG.md") or sha(os.path.join(HERE, "PREREG.md")) != PREREG_DIGEST:
        return fail("PREREG digest differs from the pinned value")
    gen_present = [n for n in GENERATED if present(n)]
    sums_present = present("SHA256SUMS")
    if not gen_present and not sums_present:
        sys.stdout.write("commit-1 state: PREREG digest matches, no result artifacts\n")
        return 3
    missing = [n for n in GENERATED if not present(n)]
    if missing or not sums_present:
        return fail("partial result state")
    import run
    tmp = os.path.realpath(tempfile.mkdtemp())
    try:
        out = os.path.join(tmp, "rerun")
        results = run.write_outputs(out)
        for name in GENERATED:
            with open(os.path.join(out, name), "rb") as fh:
                a = fh.read()
            with open(os.path.join(HERE, name), "rb") as fh:
                b = fh.read()
            if a != b:
                return fail(name + " differs from deterministic rerun")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    err = check_sums()
    if err:
        return fail(err)
    err = check_day(run.day_row(results["h1"]))
    if err:
        return fail(err)
    sys.stdout.write("commit-2 state: rerun, sums and day README ok\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
