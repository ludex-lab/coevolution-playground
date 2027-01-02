#!/usr/bin/env python3
"""w72-hypothesis-outcome-retro: one-shot retro list of stated hypothesis outcomes.

Usage:
  python3 -I -B outcome_retro.py [REPO_ROOT] [--from DATE] [--to DATE] [--reader retro|naive]

Reads the day READMEs at REPO_ROOT/experiments/YYYY-MM-DD/README.md. When
REPO_ROOT is omitted, the repo root is found from this script's location
(three folders up). The default range is 2026-12-15 .. 2027-01-01, and the
end is closed at 2027-01-01: a later --to is refused, so a day README dated
2027-01-02 or later is never read. The output is a retro list, not a finding.
"""
import hashlib
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

DAY_DIR = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
DATE = DAY_DIR
SLUG_CELL = re.compile(r"^(?:\[([^\]]+)\]\([^)]*\)|`([^`]+)`)$")
FIRST_DAY = "2026-12-15"
LAST_DAY = "2027-01-01"

LABEL = re.compile(r"([HM])([0-9]+)([a-z]?)")
VERDICT = re.compile(r"(HELD|FAILED)\b")
RANGE = re.compile(r"([HM])([0-9]+)[ 	]*[-\u2013][ 	]*(?:[HM])?([0-9]+)[ 	]+(HELD|FAILED)\b")
PROBABILITY = re.compile(r"P\([ 	]*[HM][0-9]+[a-z]?[ 	]+(?:HELD|FAILED)")
CLAUSE_END = re.compile(r"[HM][0-9]|[;:|.]")
VERDICT_FIRST = re.compile(r"[^;:|.]{0,40}?\b(?:for|on)[ 	]+([HM][0-9]+[a-z]?)")
H_LABEL = re.compile(r"(H[0-9]+[a-z]?)")
NAIVE_STOP = re.compile(r"H[0-9]|[;:|]")
CAVEAT_WORDS = (
    ("construction", re.compile(
        r"by construction|structurally certain|predetermined|near-guaranteed|near-forced", re.I)),
    ("sanity", re.compile(r"sanity check", re.I)),
    ("reported_only", re.compile(r"reported only", re.I)),
)
WINDOW_AFTER_LABEL = 60
WINDOW_AFTER_VERDICT = 40


class Deny(ValueError):
    """Input outside the accepted caps."""


def repo_root():
    """Repo root: this file lives at <root>/experiments/<day>/<slug>/outcome_retro.py."""
    return Path(__file__).resolve().parents[3]


def git_blob_sha(data):
    """Git blob SHA-1: sha1("blob <len>\0" + bytes)."""
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def day_files(root, dfrom=None, dto=None):
    """Return [(day, path)] for experiments/YYYY-MM-DD/README.md inside the range."""
    root = Path(root)
    exp = root / "experiments"
    if not exp.is_dir():
        raise Deny("no experiments folder under the repo root")
    low = max(FIRST_DAY, dfrom) if dfrom else FIRST_DAY
    high = min(LAST_DAY, dto) if dto else LAST_DAY
    found = []
    for name in sorted(os.listdir(exp)):
        if not DAY_DIR.fullmatch(name) or not (low <= name <= high):
            continue
        path = exp / name / "README.md"
        if path.is_symlink():
            raise Deny("day README is a symlink: " + name)
        if path.is_file():
            found.append((name, path))
    return found


def read_days(root, dfrom=None, dto=None):
    """Return (rows, blobs). rows: [(day, slug, result cell, whole row)].
    blobs: [{"day", "path", "git_blob"}] for each day README read."""
    rows = []
    blobs = []
    for day, path in day_files(root, dfrom, dto):
        with open(path, "rb") as fh:
            raw = fh.read()
        blobs.append({"day": day, "path": "experiments/%s/README.md" % day,
                      "git_blob": git_blob_sha(raw)})
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise Deny("not UTF-8: " + day)
        for line in text.split("\n"):
            if not (line.startswith("| [") or line.startswith("| `")):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
            if len(cells) < 3:
                raise Deny("bad table row in " + day)
            m = SLUG_CELL.match(cells[0])
            if not m:
                raise Deny("bad slug cell in " + day)
            slug = (m.group(1) or m.group(2)).rstrip("/")
            rows.append((day, slug, cells[-1], line))
    return rows, blobs


def read_rows(root, dfrom=None, dto=None):
    return read_days(root, dfrom, dto)[0]


def retro(text):
    """Retro reader: [(label, verdict)] in text order."""
    t = text.replace("`", "")
    t = PROBABILITY.sub(lambda m: " " * len(m.group(0)), t)
    events = []
    spans = []
    for m in RANGE.finditer(t):
        low, high = int(m.group(2)), int(m.group(3))
        if low <= high and high - low < 20:
            for k, n in enumerate(range(low, high + 1)):
                events.append((m.start(), k, m.group(1) + str(n), m.group(4)))
            spans.append((m.start(), m.end()))

    def covered(pos):
        return any(s <= pos < e for s, e in spans)

    for m in LABEL.finditer(t):
        if covered(m.start()):
            continue
        rest = t[m.end():m.end() + WINDOW_AFTER_LABEL]
        v = VERDICT.search(rest)
        if v and not CLAUSE_END.search(rest[:v.start()]):
            events.append((m.start(), 0, m.group(0), v.group(1)))
    for m in VERDICT.finditer(t):
        if covered(m.start()):
            continue
        lm = VERDICT_FIRST.match(t[m.end():m.end() + WINDOW_AFTER_VERDICT])
        if lm:
            events.append((m.start(), 0, lm.group(1), m.group(1)))
    events.sort(key=lambda e: (e[0], e[1]))
    return [(label, verdict) for _, _, label, verdict in events]


def naive(text):
    """Naive baseline: H labels followed soon by HELD or FAILED."""
    t = text.replace("`", "")
    found = []
    for m in H_LABEL.finditer(t):
        rest = t[m.end():m.end() + WINDOW_AFTER_LABEL]
        v = VERDICT.search(rest)
        if v and not NAIVE_STOP.search(rest[:v.start()]):
            found.append((m.group(1), v.group(1)))
    return found


def caveats(row_text):
    return [name for name, rx in CAVEAT_WORDS if rx.search(row_text)]


def reader_fn(name):
    if name == "retro":
        return retro
    if name == "naive":
        return naive
    raise Deny("bad reader")


def report(rows, reader):
    fn = reader_fn(reader)
    lines = ["reader=%s rows=%d" % (reader, len(rows))]
    total_held = total_failed = 0
    current = None
    for day, slug, cell, whole in rows:
        if day != current:
            current = day
            lines.append("day " + day)
        pairs = fn(cell)
        held = sum(1 for _, v in pairs if v == "HELD")
        failed = sum(1 for _, v in pairs if v == "FAILED")
        total_held += held
        total_failed += failed
        body = " ".join("%s=%s" % p for p in pairs) if pairs else "no_hypothesis_outcome_stated"
        flags = caveats(whole) if reader == "retro" else []
        tail = (" | caveats=" + ",".join(flags)) if flags else ""
        lines.append("  %s | %s | held=%d failed=%d%s" % (slug, body, held, failed, tail))
    lines.append("total held=%d failed=%d" % (total_held, total_failed))
    lines.append("note: totals count stated outcomes, not experiments")
    return "\n".join(lines) + "\n"


def parse_args(args):
    root = None
    dfrom = dto = None
    reader = "retro"
    i = 0
    if args and not args[0].startswith("--"):
        root = args[0]
        i = 1
    while i < len(args):
        flag = args[i]
        if flag in ("--from", "--to", "--reader") and i + 1 < len(args):
            value = args[i + 1]
            if flag == "--reader":
                if value not in ("retro", "naive"):
                    raise Deny("bad reader")
                reader = value
            elif not DATE.fullmatch(value):
                raise Deny("bad date")
            elif flag == "--from":
                dfrom = value
            else:
                if value > LAST_DAY:
                    raise Deny("--to must not be later than " + LAST_DAY)
                dto = value
            i += 2
        else:
            raise Deny("bad argument " + flag)
    if root is None:
        root = repo_root()
    elif not os.path.isdir(root):
        raise Deny("not a directory")
    return root, dfrom, dto, reader


def main(argv):
    try:
        root, dfrom, dto, reader = parse_args(argv[1:])
        text = report(read_rows(root, dfrom, dto), reader)
    except (Deny, OSError) as exc:
        sys.stderr.write("DENY: %s\n" % exc)
        return 2
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
