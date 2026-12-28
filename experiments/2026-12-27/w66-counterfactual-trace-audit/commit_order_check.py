#!/usr/bin/env python3
"""Two-commit order and tamper guard for w66-counterfactual-trace-audit.

Exit codes:
  3: Commit 1 state (PREREG + code + tests present, Commit 2 results pending).
  0: Commit 2 state verified (PREREG byte-identical, checksums intact, deterministic
     rerun matches committed results_main.out, demo.out, audit.out, both READMEs present).
  1: Tamper or hygiene failure.
"""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import audit as audit_mod  # noqa: E402
import trace_audit as ta  # noqa: E402

PREREG_SHA256 = "dd6fc9fc2cd8c0830f37a318e2405467063fbd20f7f2d0cb0497294f42924683"
SLUG = "w66-counterfactual-trace-audit"
FOOTER = "Do not merge experiment PRs without Ork review."

COMMIT2_FILES = (
    "results_main.out",
    "demo.out",
    "audit.out",
    "SHA256SUMS",
    "README.md",
)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def compute_locked_seed(prereg_digest):
    raw = f"{SLUG}:{prereg_digest}".encode("ascii")
    val = int(hashlib.sha256(raw).hexdigest(), 16) % 2147483647
    return 1 if val == 0 else val


def fail(msg):
    sys.stderr.write(f"FAIL: {msg}\n")
    sys.exit(1)


def verify_hygiene(exp_dir):
    for root, dirs, files in os.walk(exp_dir):
        if "__pycache__" in dirs:
            fail(f"forbidden __pycache__ directory in {root}")
        for fn in files:
            if fn.endswith(".pyc") or fn.endswith(".html"):
                fail(f"forbidden artifact {fn} in {root}")


def verify_sha256sums(exp_dir):
    sums_path = os.path.join(exp_dir, "SHA256SUMS")
    if not os.path.isfile(sums_path):
        fail("SHA256SUMS missing")
    entries = {}
    with open(sums_path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line:
                continue
            parts = line.split("  ", 1)
            if len(parts) != 2:
                fail(f"invalid checksum line: {line!r}")
            digest, rel = parts
            entries[rel] = digest

    # Every regular file in exp_dir except SHA256SUMS must be covered
    actual_files = sorted(
        fn for fn in os.listdir(exp_dir)
        if os.path.isfile(os.path.join(exp_dir, fn)) and fn != "SHA256SUMS"
    )
    if sorted(entries.keys()) != actual_files:
        fail(f"SHA256SUMS file set mismatch: expected {actual_files}, got {sorted(entries.keys())}")
    for rel, expected in entries.items():
        actual = sha256_file(os.path.join(exp_dir, rel))
        if actual != expected:
            fail(f"SHA256SUMS digest mismatch for {rel}")


def verify_day_readme(exp_dir):
    day_readme = os.path.join(os.path.dirname(exp_dir), "README.md")
    if not os.path.isfile(day_readme):
        fail("day README.md missing")
    text = open(day_readme, "r", encoding="utf-8").read()
    if not text.endswith("\n"):
        fail("day README.md missing trailing newline")
    if ("<" * 7) in text or (">" * 7) in text:
        fail("day README.md contains conflict markers")
    if SLUG not in text:
        fail(f"day README.md missing row for {SLUG}")
    lines = text.splitlines()
    if not lines or lines[-1] != FOOTER:
        fail("day README.md footer mismatch on last line")
    if text.count(FOOTER) != 1:
        fail("day README.md footer appears more than once")


def main():
    exp_dir = HERE
    verify_hygiene(exp_dir)

    prereg_path = os.path.join(exp_dir, "PREREG.md")
    if not os.path.isfile(prereg_path):
        fail("PREREG.md missing")
    actual_prereg = sha256_file(prereg_path)
    if actual_prereg != PREREG_SHA256:
        fail(f"PREREG digest drift: expected {PREREG_SHA256}, got {actual_prereg}")

    present = [fn for fn in COMMIT2_FILES if os.path.exists(os.path.join(exp_dir, fn))]
    if not present:
        sys.stdout.write("PENDING: commit 2 results not yet generated\n")
        sys.exit(3)

    missing = [fn for fn in COMMIT2_FILES if not os.path.isfile(os.path.join(exp_dir, fn))]
    if missing:
        fail(f"incomplete commit 2 artifacts, missing: {missing}")

    exp_readme = open(os.path.join(exp_dir, "README.md"), "r", encoding="utf-8").read().strip()
    if not exp_readme:
        fail("experiment README.md is empty")

    verify_day_readme(exp_dir)
    verify_sha256sums(exp_dir)

    # Bind committed result bytes to deterministic rerun (catches edits even if SHA256SUMS updated)
    locked_seed = compute_locked_seed(actual_prereg)
    scratch = tempfile.mkdtemp(prefix="w66_coc_")
    try:
        out_main = os.path.join(scratch, "main")
        proc = subprocess.run(
            [sys.executable, "-I", "-B", os.path.join(exp_dir, "trace_audit.py"), "--out", out_main, "--seed", str(locked_seed), "--demo"],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or proc.stderr != "":
            fail(f"deterministic rerun failed: rc={proc.returncode} err={proc.stderr!r}")
        rerun_bytes = open(os.path.join(out_main, "result.txt"), "rb").read()
        committed_main = open(os.path.join(exp_dir, "results_main.out"), "rb").read()
        committed_demo = open(os.path.join(exp_dir, "demo.out"), "rb").read()
        if rerun_bytes != committed_main:
            fail("results_main.out bytes do not match deterministic rerun")
        if rerun_bytes != committed_demo or proc.stdout.encode("utf-8") != committed_demo:
            fail("demo.out bytes do not match deterministic rerun")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    # Bind audit.out to deterministic 400-seed rerun
    rerun_audit = audit_mod.format_audit(30001, 400).encode("utf-8")
    committed_audit = open(os.path.join(exp_dir, "audit.out"), "rb").read()
    if rerun_audit != committed_audit:
        fail("audit.out bytes do not match deterministic rerun")

    sys.stdout.write(f"OK: commit 2 verified (seed={locked_seed})\n")
    sys.exit(0)


if __name__ == "__main__":
    main()
