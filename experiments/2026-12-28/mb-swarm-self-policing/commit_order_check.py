#!/usr/bin/env python3
"""Verify commit 1 (results pending -> exit 3) vs commit 2 (verified -> exit 0)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import sim

COMMIT1_FILES = (
    "PREREG.md",
    "sim.py",
    "commit_order_check.py",
    "test_swarm.py",
)

COMMIT2_FILES = (
    "SHA256SUMS",
    "audit.out",
    "locked_results.json",
    "locked_summary.txt",
    "README.md",
)

GENERATED_ARTIFACTS = (
    "audit.out",
    "locked_results.json",
    "locked_summary.txt",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_dir(tool_dir: Path) -> int:
    for fname in COMMIT1_FILES:
        if not (tool_dir / fname).is_file():
            sys.stderr.write(f"error: missing commit-1 file {fname}\n")
            return 1

    day_readme = tool_dir.parent / "README.md"
    present_c2 = [fname for fname in COMMIT2_FILES if (tool_dir / fname).is_file()]
    has_day_readme = day_readme.is_file()

    if not present_c2 and not has_day_readme:
        print("commit 1 state: PREREG and code present; results pending")
        return 3

    missing_c2 = [fname for fname in COMMIT2_FILES if not (tool_dir / fname).is_file()]
    if missing_c2:
        sys.stderr.write(
            f"error: incomplete commit-2 state; missing {', '.join(missing_c2)}\n"
        )
        return 1
    if not has_day_readme:
        sys.stderr.write("error: missing day README.md\n")
        return 1

    sums_path = tool_dir / "SHA256SUMS"
    recorded: dict[str, str] = {}
    for lineno, raw in enumerate(sums_path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        parts = raw.split("  ", 1)
        if len(parts) != 2:
            sys.stderr.write(f"error: bad format in SHA256SUMS line {lineno}\n")
            return 1
        digest, fname = parts
        recorded[fname] = digest

    required_in_sums = set(COMMIT1_FILES) | (set(COMMIT2_FILES) - {"SHA256SUMS"})
    missing_in_sums = sorted(required_in_sums - set(recorded.keys()))
    if missing_in_sums:
        sys.stderr.write(
            f"error: SHA256SUMS missing entries: {', '.join(missing_in_sums)}\n"
        )
        return 1

    for fname, expected_hex in sorted(recorded.items()):
        target = tool_dir / fname
        if not target.is_file():
            sys.stderr.write(f"error: SHA256SUMS references missing file {fname}\n")
            return 1
        actual_hex = sha256_file(target)
        if actual_hex != expected_hex:
            sys.stderr.write(f"error: SHA256 mismatch for {fname}\n")
            return 1

    recomputed = sim.build_artifacts(tool_dir / "PREREG.md")
    for fname in GENERATED_ARTIFACTS:
        disk_bytes = (tool_dir / fname).read_bytes()
        if disk_bytes != recomputed[fname]:
            sys.stderr.write(
                f"error: {fname} does not match deterministic rerun from PREREG.md\n"
            )
            return 1

    payload = json.loads(recomputed["locked_results.json"].decode("utf-8"))
    readme_text = (tool_dir / "README.md").read_text(encoding="utf-8")
    h1 = payload["evaluation"]["hypotheses"]["H1"]
    h2 = payload["evaluation"]["hypotheses"]["H2"]
    required_tokens = [
        payload["prereg_sha256"],
        str(payload["locked_seed"]),
        h1["verdict"],
        h1["mixed_baseline_exploit_ratio"]["exact"],
        h1["mixed_111_exploit_ratio"]["exact"],
        h1["cut"]["exact"],
        h2["verdict"],
        h2["non_reporting_111_fire_rate"]["exact"],
    ]
    for tok in required_tokens:
        if tok not in readme_text:
            sys.stderr.write(f"error: README.md missing locked token {tok}\n")
            return 1

    day_text = day_readme.read_text(encoding="utf-8")
    if not day_text.endswith("\n"):
        sys.stderr.write("error: day README.md missing trailing newline\n")
        return 1
    if "mb-swarm-self-policing" not in day_text:
        sys.stderr.write("error: day README.md missing experiment row\n")
        return 1
    footer = "Do not merge experiment PRs without Ork review."
    if day_text.count(footer) != 1 or not day_text.rstrip("\n").endswith(footer):
        sys.stderr.write("error: day README.md footer check failed\n")
        return 1

    print("commit 2 state: verified against SHA256SUMS and deterministic rerun")
    return 0


def main() -> int:
    return check_dir(Path(__file__).parent)


if __name__ == "__main__":
    raise SystemExit(main())
