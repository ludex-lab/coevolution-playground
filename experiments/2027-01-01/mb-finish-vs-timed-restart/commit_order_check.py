"""Check commit-1 and commit-2 states without using git."""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import model as m
import run as r
import finalize as f

PREREG_SHA256 = "d697d5b3c31fc732263fd78d4cd273e5f143c0d0d36dcd2d216b2f308ebd924b"


def check(folder=HERE, rebuild=None):
    folder = Path(folder)
    try:
        prereg = (folder / "PREREG.md").read_bytes()
        if m.digest(prereg) != PREREG_SHA256:
            return 1, "PREREG.md differs from its recorded digest"
        files = set(f.folder_files(folder))
        base = set(r.BASE_FILES)
        if files == base:
            return 3, "commit-1 state: waiting for results"
        complete = base | {"SHA256SUMS"} | set(r.GENERATED)
        if files != complete:
            missing = sorted(complete - files)
            extra = sorted(files - complete)
            return 1, f"unexpected files or incomplete results; missing={missing}; extra={extra}"
        if (folder / "SHA256SUMS").read_bytes() != f.sums_bytes(folder):
            return 1, "checksum manifest does not exactly match the folder"
        result = json.loads((folder / "results.json").read_bytes())
        commit1 = result["commit1"]
        ls_remote = result["ls_remote"]
        r.validate_evidence(commit1, ls_remote)
        if rebuild is None:
            rebuild = r.build_locked
        expected = rebuild(commit1, ls_remote)
        for name in r.GENERATED:
            if (folder / name).read_bytes() != expected[name]:
                return 1, "generated output differs from rerun: " + name
        row = expected["day-row.md"].decode("utf-8").rstrip("\n")
        day = folder.parent / "README.md"
        if day.is_symlink() or not day.is_file():
            return 1, "day README is missing or is a symlink"
        problems = f.day_problems(day.read_bytes().decode("utf-8"), row)
        if problems:
            return 1, "; ".join(problems)
        return 0, "commit-2 state: outputs, checksums and day README match"
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return 1, "check failed: " + str(exc)


def main():
    if len(sys.argv) != 1:
        print("usage: python3 -I -B commit_order_check.py", file=sys.stderr)
        return 2
    code, message = check()
    print(message)
    return code


if __name__ == "__main__":
    sys.exit(main())
