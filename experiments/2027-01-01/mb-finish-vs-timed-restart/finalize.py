"""Copy evaluation output into the experiment folder and update the day README."""
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import model as m
import run as r

HEADER = "| experiment folder | paper | one-line result |"
SEPARATOR = "|---|---|---|"


def markers():
    return ("<" * 7, ">" * 7, "=" * 7, "|" * 7)


def has_conflicts(text):
    for line in text.splitlines():
        for marker in markers():
            if line.startswith(marker):
                if marker == "=" * 7:
                    if line.rstrip() == marker:
                        return True
                elif len(line) == 7 or line[7:8] in (" ", "\t", "\r"):
                    return True
    return False


def day_problems(text, row, require_row=True):
    problems = []
    if has_conflicts(text):
        problems.append("day README contains conflict markers")
    lines = text.splitlines()
    if text.count(r.FOOTER) != 1 or not lines or lines[-1] != r.FOOTER or not text.endswith("\n"):
        problems.append("day README must end with the footer exactly once")
    if require_row:
        if lines.count(row) != 1 or text.count(row) != 1:
            problems.append("day README must contain this experiment row exactly once")
        elif row not in table_rows(text):
            problems.append("this experiment row is outside the day README table")
    return problems


def table_bounds(lines):
    for i in range(len(lines) - 1):
        if lines[i] == HEADER and lines[i + 1] == SEPARATOR:
            end = i + 2
            while end < len(lines) and lines[end].startswith("|"):
                end += 1
            return i, end
    return None


def table_rows(text):
    lines = text.splitlines()
    bounds = table_bounds(lines)
    if bounds is None:
        return []
    return lines[bounds[0] + 2:bounds[1]]


def update_day(existing, row):
    if existing is None:
        return (
            "# experiments/2027-01-01\n\n"
            + HEADER + "\n" + SEPARATOR + "\n"
            + row + "\n\n" + r.FOOTER + "\n"
        )
    problems = day_problems(existing, row, require_row=False)
    if problems:
        raise r.Denial("; ".join(problems))
    lines = [part + "\n" for part in existing[:-1].split("\n")]
    bounds = table_bounds(existing.splitlines())
    if bounds is None:
        raise r.Denial("day README has no matching three-column table")
    for line in lines[bounds[0] + 2:bounds[1]]:
        cells = line.strip().strip("|").split("|")
        if cells and cells[0].strip().strip(chr(96)) == r.EXPERIMENT:
            raise r.Denial("day README already contains this experiment")
    lines.insert(bounds[1], row + "\n")
    updated = "".join(lines)
    problems = day_problems(updated, row)
    if problems:
        raise r.Denial("; ".join(problems))
    return updated


def folder_files(folder):
    folder = Path(folder)
    found = []
    for base, dirs, files in os.walk(folder, followlinks=False):
        for name in dirs + files:
            path = Path(base) / name
            if path.is_symlink():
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
        text += f"{m.digest((folder / name).read_bytes())}  {name}\n"
    return text.encode("utf-8")


def install(source, folder=HERE, expected=None):
    source = Path(source)
    folder = Path(folder)
    expected_names = set(r.GENERATED)
    if set(p.name for p in source.iterdir()) != expected_names:
        raise r.Denial("source folder does not contain exactly the generated files")
    data = {}
    for name in r.GENERATED:
        path = source / name
        if path.is_symlink() or not path.is_file():
            raise r.Denial("invalid generated file: " + name)
        data[name] = path.read_bytes()
    if expected is not None and data != expected:
        raise r.Denial("source output differs from the recomputed evaluation")
    if set(folder_files(folder)) != set(r.BASE_FILES):
        raise r.Denial("experiment folder is not in the commit-1 state")

    row_text = data["day-row.md"].decode("utf-8")
    if not row_text.endswith("\n") or len(row_text.splitlines()) != 1:
        raise r.Denial("invalid day row")
    row = row_text[:-1]
    day = folder.parent / "README.md"
    if day.is_symlink():
        raise r.Denial("day README is a symlink")
    existing = day.read_bytes().decode("utf-8") if day.exists() else None
    updated = update_day(existing, row)

    for name in r.GENERATED:
        with open(folder / name, "xb") as handle:
            handle.write(data[name])
    (folder / "SHA256SUMS").write_bytes(sums_bytes(folder))
    day.write_bytes(updated.encode("utf-8"))


def main(argv=None):
    parser = r.Parser(description="Install evaluation output and write checksums.")
    parser.add_argument("--source", required=True)
    args = parser.parse_args(argv)
    try:
        import json
        import commit_order_check as c
        source = r.inspect_path(args.source)
        if not source.is_dir():
            raise r.Denial("--source must be a folder")
        prereg = (HERE / "PREREG.md").read_bytes()
        if m.digest(prereg) != c.PREREG_SHA256:
            raise r.Denial("PREREG.md differs from its recorded digest")
        result = json.loads((source / "results.json").read_bytes())
        commit1 = result["commit1"]
        ls_remote = result["ls_remote"]
        r.validate_evidence(commit1, ls_remote)
        expected = r.build_locked(commit1, ls_remote)
        install(source, HERE, expected=expected)
    except (r.Denial, OSError, ValueError, KeyError, TypeError) as exc:
        print("DENY: " + str(exc), file=sys.stderr)
        return 2
    print("Installed results, day README row and checksums.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
