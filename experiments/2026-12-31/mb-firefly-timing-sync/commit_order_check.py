"""Check the commit-1 and commit-2 states of mb-firefly-timing-sync without git.

Exit 3: commit-1 state (only the commit-1 files are present).
Exit 0: commit-2 state, and every generated file matches a rerun, SHA256SUMS is exact,
        and ../README.md has this experiment's row exactly once, no conflict markers,
        and the footer once on the last line.
Exit 1: anything else.
"""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)

import firefly_sim  # noqa: E402

PREREG_SHA256 = "6d6f910e3602889644f993401a9c1aeebeb6c335ce88da2e7862497fa2bb7256"
COMMIT1_FILES = frozenset({
    "PREREG.md",
    "firefly_sim.py",
    "run_experiment.py",
    "test_experiment.py",
    "commit_order_check.py",
})
GENERATED_FILES = ("results.json", "RESULTS.md", "calibration.json", "audit.json", "README.md")
COMMIT2_FILES = COMMIT1_FILES | frozenset(GENERATED_FILES) | {"SHA256SUMS"}
FOOTER = firefly_sim.FOOTER
MARKERS = firefly_sim.MARKERS


def _read(path):
    with open(path, "rb") as fh:
        return fh.read()


def _folder_files(folder):
    names = set()
    for name in os.listdir(folder):
        if os.path.isfile(os.path.join(folder, name)):
            names.add(name)
        else:
            return None
    return names


def check_day_readme(day_path, row):
    if not os.path.isfile(day_path):
        return "day README missing"
    text = _read(day_path).decode("utf-8")
    for marker in MARKERS:
        if marker in text:
            return "conflict marker in day README"
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    if not lines or lines[-1] != FOOTER:
        return "footer is not the last line"
    if sum(1 for ln in lines if ln.strip() == FOOTER) != 1 or text.count(FOOTER) != 1:
        return "footer count is not one"
    want = row.rstrip("\n")
    if sum(1 for ln in lines if ln == want) != 1:
        return "experiment row is not present exactly once"
    if sum(1 for ln in lines if ln.startswith(firefly_sim.ROW_PREFIX)) != 1:
        return "experiment row prefix appears more than once"
    return None


def check(folder, seeds, prereg_sha256=PREREG_SHA256):
    names = _folder_files(folder)
    if names is None:
        return 1, "unexpected subdirectory"
    prereg = os.path.join(folder, "PREREG.md")
    if not os.path.isfile(prereg):
        return 1, "PREREG.md missing"
    if hashlib.sha256(_read(prereg)).hexdigest() != prereg_sha256:
        return 1, "PREREG.md digest differs from the pinned digest"
    if names == COMMIT1_FILES:
        return 3, "commit-1 state"
    if names != COMMIT2_FILES:
        return 1, "folder contents match neither state"
    day_path = os.path.join(os.path.dirname(os.path.abspath(folder)), "README.md")
    existing = None
    if os.path.isfile(day_path):
        existing = _read(day_path).decode("utf-8")
    files, _day, summ = firefly_sim.generate_outputs(seeds, existing)
    for name in GENERATED_FILES:
        if _read(os.path.join(folder, name)) != files[name].encode("utf-8"):
            return 1, "%s differs from a rerun" % name
    expected_sums = firefly_sim.sums_text(folder, {})
    if _read(os.path.join(folder, "SHA256SUMS")).decode("utf-8") != expected_sums:
        return 1, "SHA256SUMS is not exact"
    problem = check_day_readme(day_path, firefly_sim.day_row(summ))
    if problem is not None:
        return 1, problem
    return 0, "commit-2 state"


def main():
    code, msg = check(HERE, firefly_sim.locked_seeds())
    sys.stdout.write("%s\n" % msg)
    return code


if __name__ == "__main__":
    sys.exit(main())
