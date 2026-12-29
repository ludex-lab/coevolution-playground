#!/usr/bin/env python3
"""Run mb-forgetting-choice-leak: calibration, audit, then the locked evaluation.

Usage: python3 -I -B run_experiment.py --out DIR
DIR must be a new or empty folder, and must not be the tool folder, inside it,
or above it. Otherwise the run prints DENY and exits 2.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from fractions import Fraction
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import choice_leak as cl  # noqa: E402

ARTIFACTS = ("calibration.json", "audit.json", "results.json", "RESULTS.md")


def deny(message: str) -> None:
    sys.stderr.write("DENY: " + message + "\n")
    raise SystemExit(2)


def _has_symlink_component(path_text: str) -> bool:
    full = path_text if os.path.isabs(path_text) else os.path.join(os.getcwd(), path_text)
    parts = Path(full).parts
    cur = Path(parts[0])
    if os.path.islink(cur):
        return True
    for part in parts[1:]:
        if part in ("", "."):
            continue
        if part == "..":
            cur = cur.parent
            continue
        cur = cur / part
        if os.path.islink(cur):
            return True
    return False


def validate_out_dir(out_arg: str, tool_dir: Path) -> Path:
    if out_arg is None or not out_arg.strip():
        deny("--out path must not be empty")
    if _has_symlink_component(out_arg):
        deny("--out path contains a symlink component")
    candidate = Path(os.path.normpath(os.path.abspath(out_arg)))
    tool_real = tool_dir.resolve()
    for cand in {candidate, candidate.resolve(strict=False)}:
        for tool in {tool_dir, tool_real}:
            if cand == tool:
                deny("--out must not be the tool folder")
            if tool in cand.parents:
                deny("--out must not be inside the tool folder")
            if cand in tool.parents:
                deny("--out must not be above the tool folder")
    if os.path.lexists(candidate):
        if not candidate.is_dir():
            deny("--out exists and is not a folder")
        if any(candidate.iterdir()):
            deny("--out folder must be empty")
    else:
        try:
            candidate.mkdir(parents=True)
        except OSError as exc:
            deny(f"cannot create --out folder: {exc}")
    return candidate


def dumps(obj) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")


def batch_record(label: str) -> dict:
    seed = cl.seed_from_label(label)
    batch = cl.run_batch(seed)
    ev = cl.evaluate(batch["means"])
    san = cl.sanity(batch)
    return {
        "label": label,
        "seed": str(seed),
        "n_users": batch["n_users"],
        "means": {arm: cl.frac_obj(batch["means"][arm]) for arm in cl.ARMS},
        "delete_minus_retain": cl.frac_obj(ev["delete_minus_retain"]),
        "seed_repeat_minus_retain": cl.frac_obj(ev["seed_repeat_minus_retain"]),
        "H1": ev["H1"],
        "H2": ev["H2"],
        "S2": san["S2_retain_delete_identical_through_session_7"],
        "S4": san["S4_fresh_at_least_retain"],
        "seed_repeat_equals_retain_user_count": san["seed_repeat_equals_retain_user_count"],
    }


def prior_block(name: str, labels: tuple) -> dict:
    rows = [batch_record(label) for label in labels]
    count = len(rows)
    h1 = sum(1 for r in rows if r["H1"] == "HELD")
    h2 = sum(1 for r in rows if r["H2"] == "HELD")
    diffs = [Fraction(r["delete_minus_retain"]["exact"]) for r in rows]
    mean_diff = sum(diffs, Fraction(0)) / count
    return {
        "set": name,
        "batches": count,
        "users_per_batch": cl.USERS_PER_BATCH,
        "H1_held_count": h1,
        "H1_held_rate": cl.frac_obj(Fraction(h1, count)),
        "H2_held_count": h2,
        "H2_held_rate": cl.frac_obj(Fraction(h2, count)),
        "mean_delete_minus_retain": cl.frac_obj(mean_diff),
        "min_delete_minus_retain": cl.frac_obj(min(diffs)),
        "max_delete_minus_retain": cl.frac_obj(max(diffs)),
        "S2_all_batches": all(r["S2"] for r in rows),
        "S4_all_batches": all(r["S4"] for r in rows),
        "seed_repeat_equals_retain_all_batches": all(
            r["seed_repeat_equals_retain_user_count"] == r["n_users"] for r in rows
        ),
        "rows": rows,
    }


def locked_block(prereg_sha: str) -> dict:
    seed = cl.seed_from_label(cl.LOCKED_LABEL)
    batch = cl.run_batch(seed)
    ev = cl.evaluate(batch["means"])
    san = cl.sanity(batch)
    per_user = {
        arm: [cl.frac_str(v) for v in batch["per_user"][arm]] for arm in cl.ARMS
    }
    return {
        "label": cl.LOCKED_LABEL,
        "seed": str(seed),
        "prereg_sha256": prereg_sha,
        "n_users": batch["n_users"],
        "agent_seed": str(batch["agent_seed"]),
        "means": {arm: cl.frac_obj(batch["means"][arm]) for arm in cl.ARMS},
        "delete_minus_retain": cl.frac_obj(ev["delete_minus_retain"]),
        "seed_repeat_minus_retain": cl.frac_obj(ev["seed_repeat_minus_retain"]),
        "hypotheses": {
            "H1": {
                "statement": "delete reveals at least 1/5 more than retain (delete-retain >= 1/5)",
                "cut": cl.frac_obj(cl.H1_CUT),
                "observed": cl.frac_obj(ev["delete_minus_retain"]),
                "verdict": ev["H1"],
            },
            "H2": {
                "statement": "seed-repeat <= retain + 1/50",
                "margin": cl.frac_obj(cl.H2_MARGIN),
                "observed": cl.frac_obj(ev["seed_repeat_minus_retain"]),
                "verdict": ev["H2"],
            },
        },
        "sanity": {
            "S2_retain_delete_identical_through_session_7": san[
                "S2_retain_delete_identical_through_session_7"
            ],
            "S4_fresh_at_least_retain": san["S4_fresh_at_least_retain"],
            "seed_repeat_equals_retain_user_count": san["seed_repeat_equals_retain_user_count"],
        },
        "per_user_leakage": per_user,
        "acceptable_set_sizes": [len(u["acceptable"]) for u in batch["users"]],
    }


def build_artifacts(tool_dir: Path) -> dict:
    prereg = tool_dir / "PREREG.md"
    if not prereg.is_file():
        deny("PREREG.md missing in tool folder")
    prereg_sha = hashlib.sha256(prereg.read_bytes()).hexdigest()
    calibration = prior_block("calibration", cl.CALIBRATION_LABELS)
    audit = prior_block("audit", cl.AUDIT_LABELS)
    locked = locked_block(prereg_sha)
    locked_again = locked_block(prereg_sha)
    s1 = dumps(locked) == dumps(locked_again)
    locked["sanity"]["S1_deterministic_replay_byte_identical"] = s1
    results = {
        "experiment": "mb-forgetting-choice-leak",
        "paper": "https://arxiv.org/abs/2612.39085",
        "prereg_sha256": prereg_sha,
        "locked": locked,
        "prior": {
            "calibration": {k: v for k, v in calibration.items() if k != "rows"},
            "audit": {k: v for k, v in audit.items() if k != "rows"},
        },
    }
    return {
        "calibration.json": dumps(calibration),
        "audit.json": dumps(audit),
        "results.json": dumps(results),
        "RESULTS.md": summary_text(results).encode("utf-8"),
    }


def _row(name: str, obj: dict) -> str:
    return f"| {name} | {obj['exact']} | {obj['decimal']} |"


def summary_text(results: dict) -> str:
    lk = results["locked"]
    lines = [
        "# RESULTS: mb-forgetting-choice-leak",
        "",
        f"Digest of PREREG.md: {results['prereg_sha256']}",
        f"Locked label: {lk['label']}",
        f"Locked seed: {lk['seed']}",
        f"Users: {lk['n_users']}",
        "",
        "## Locked leakage (per-user mean, exact fraction)",
        "",
        "| arm | exact | decimal |",
        "|---|---|---|",
    ]
    for arm in cl.ARMS:
        lines.append(_row(arm, lk["means"][arm]))
    lines.append(_row("delete-retain", lk["delete_minus_retain"]))
    lines.append(_row("seed-repeat-retain", lk["seed_repeat_minus_retain"]))
    h1 = lk["hypotheses"]["H1"]
    h2 = lk["hypotheses"]["H2"]
    lines += [
        "",
        "## Stress hypotheses",
        "",
        f"- H1: delete-retain >= 1/5. Observed {h1['observed']['exact']} ({h1['observed']['decimal']}). {h1['verdict']}.",
        f"- H2: seed-repeat <= retain + 1/50. Observed seed-repeat-retain {h2['observed']['exact']} ({h2['observed']['decimal']}). {h2['verdict']}.",
        "",
        "## Sanity checks",
        "",
    ]
    for key, value in lk["sanity"].items():
        lines.append(f"- {key}: {value}")
    lines += ["", "## Prior HELD rates (disjoint seed sets)", ""]
    for name in ("calibration", "audit"):
        p = results["prior"][name]
        lines.append(
            f"- {name}: {p['batches']} batches of {p['users_per_batch']} users; "
            f"H1 HELD {p['H1_held_count']}/{p['batches']} ({p['H1_held_rate']['exact']}); "
            f"H2 HELD {p['H2_held_count']}/{p['batches']} ({p['H2_held_rate']['exact']}); "
            f"mean delete-retain {p['mean_delete_minus_retain']['exact']}"
        )
    lines += ["", "Implementation complete, not self-verified.", ""]
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run mb-forgetting-choice-leak.")
    parser.add_argument("--out", required=True, help="New or empty output folder.")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        if exc.code not in (0, None):
            raise SystemExit(2)
        return 0
    out_dir = validate_out_dir(args.out, TOOL_DIR)
    artifacts = build_artifacts(TOOL_DIR)
    for name in ARTIFACTS:
        (out_dir / name).write_bytes(artifacts[name])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
