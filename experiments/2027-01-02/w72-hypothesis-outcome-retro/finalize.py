#!/usr/bin/env python3
"""Install generated results into the experiment folder and write SHA256SUMS.

Usage:
  python3 -I -B finalize.py --source DIR

DIR is the output folder of run.py. Also creates the day README
(../README.md) with this experiment's row if it does not exist, or adds the
row if it is missing. Existing content of the day README is never removed.
The manifest SHA256SUMS covers only files inside this experiment folder.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import run as r

DAY_HEADER = "# experiments/2027-01-02\n\n| experiment folder | paper | one-line result |\n|---|---|---|\n"


def folder_files(folder):
    folder = Path(folder)
    found = []
    for base, dirs, files in os.walk(folder, followlinks=False):
        for name in dirs + files:
            if (Path(base) / name).is_symlink():
                raise ValueError("symlink inside experiment folder")
        for name in files:
            path = Path(base) / name
            if not path.is_file():
                raise ValueError("nonregular file inside experiment folder")
            found.append(path.relative_to(folder).as_posix())
    return sorted(found)


def sums_bytes(folder):
    folder = Path(folder)
    text = ""
    for name in folder_files(folder):
        if name == "SHA256SUMS":
            continue
        text += "%s  %s\n" % (hashlib.sha256((folder / name).read_bytes()).hexdigest(), name)
    return text.encode("utf-8")


def has_conflicts(text):
    for line in text.split("\n"):
        if line.startswith("<" * 7) or line.startswith(">" * 7) or line.startswith("=" * 7):
            return True
    return False


def day_problems(text, row):
    problems = []
    if has_conflicts(text):
        problems.append("day README contains conflict markers")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    if (text.count(r.FOOTER) != 1 or not lines or lines[-1] != r.FOOTER
            or not text.endswith("\n")):
        problems.append("day README must end with the footer exactly once")
    if lines.count(row) != 1:
        problems.append("day README must contain this experiment row exactly once")
    if "| experiment folder | paper | one-line result |" not in lines:
        problems.append("day README table header missing")
    return problems


def place_day_row(day_path, row):
    if day_path.is_symlink():
        raise r.Denial("day README is a symlink")
    if not day_path.exists():
        day_path.write_text(DAY_HEADER + row + "\n\n" + r.FOOTER + "\n", encoding="utf-8")
        return
    text = day_path.read_bytes().decode("utf-8")
    if row in text.split("\n"):
        return
    lines = text.split("\n")
    # insert after the last table row of the first table
    last = None
    for i, line in enumerate(lines):
        if line.startswith("|"):
            last = i
    if last is None:
        raise r.Denial("day README has no table; not changing it")
    lines.insert(last + 1, row)
    day_path.write_text("\n".join(lines), encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    try:
        args = parser.parse_args(argv)
        source = Path(args.source)
        result = json.loads((source / "results.json").read_bytes())
        expected = r.build(result["commit1"], result["ls_remote"])
        for name in r.GENERATED:
            if (source / name).read_bytes() != expected[name]:
                raise r.Denial("source file differs from rerun: " + name)
        present = set(folder_files(HERE))
        if present != set(r.BASE_FILES):
            raise r.Denial("experiment folder is not in the commit-1 state")
        for name in r.GENERATED:
            (HERE / name).write_bytes(expected[name])
        (HERE / "SHA256SUMS").write_bytes(sums_bytes(HERE))
        place_day_row(HERE.parent / "README.md", expected["day-row.md"].decode("utf-8").rstrip("\n"))
    except (r.Denial, OSError, ValueError, KeyError, TypeError) as exc:
        print("DENY: " + str(exc), file=sys.stderr)
        return 2
    except SystemExit as exc:
        return 2 if exc.code else 0
    print("Installed results, day README row and checksums.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
