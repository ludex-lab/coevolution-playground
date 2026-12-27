"""CLI entry point for mb-forget-stale-history.

Requires --out <dir> pointing to a non-existent path (created) or an existing
empty real directory outside the tool folder (not the tool folder, a
descendant, an ancestor, a symlink, a file, or a non-empty directory).
"""

from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from forget_sim import (
    AUDIT_SEED_COUNT,
    AUDIT_SEED_START,
    CAL_SEED_COUNT,
    CAL_SEED_START,
    H1_MAX_OVERALL_GAP,
    H1_MIN_HOLD_LOSS,
    H1_MIN_SLIP_GAIN,
    H2_MIN_MARGIN,
    H3_MIN_ADVANTAGE_DIFF,
    MASTER_SEED,
    MASTER_SEED_STRING,
    N_PER_BRANCH,
    POLICIES,
    TAU,
    TOTAL_EPISODES,
    evaluate_hypotheses,
    frac_pct,
    frac_str,
    run_sanity_checks,
    run_seed,
    run_seed_batch,
)


def _deny_out(reason: str) -> int:
    sys.stderr.write(f"DENY bad_out: {reason}\n")
    return 2


def _has_symlink_component(path: Path) -> bool:
    cur = Path(os.path.abspath(str(path)))
    for candidate in (cur, *cur.parents):
        if os.path.islink(candidate):
            return True
    return False


def validate_out_dir(raw_out: str) -> tuple[Path | None, str | None]:
    if not raw_out or not raw_out.strip():
        return None, "empty --out path"
    out_path = Path(os.path.abspath(raw_out))
    if _has_symlink_component(out_path):
        return None, "symlink path refused"

    tool_dir = SCRIPT_DIR.resolve()
    try:
        resolved_out = out_path.resolve(strict=False)
    except OSError:
        return None, "path resolution error"

    if resolved_out == tool_dir:
        return None, "tool folder refused"
    if tool_dir in resolved_out.parents:
        return None, "descendant of tool folder refused"
    if resolved_out in tool_dir.parents:
        return None, "ancestor of tool folder refused"

    if out_path.exists():
        if out_path.is_symlink():
            return None, "symlink target refused"
        if not out_path.is_dir():
            return None, "non-directory target refused"
        try:
            with os.scandir(out_path) as it:
                if any(True for _ in it):
                    return None, "non-empty directory refused"
        except OSError:
            return None, "unreadable directory refused"
        return out_path, None

    try:
        out_path.mkdir(parents=True, exist_ok=False)
    except OSError:
        return None, "directory creation refused"
    return out_path, None


def _file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render_results_md(payload: dict) -> str:
    metrics = payload["locked_run"]["metrics"]
    sanity = payload["locked_run"]["sanity"]
    hyps = payload["locked_run"]["hypotheses"]
    cal = payload["calibration_batch"]
    aud = payload["audit_batch"]

    lines = [
        "# Results: `mb-forget-stale-history`",
        "",
        "Toy only, not a paper reproduction. Idea from arXiv 2612.41181 (https://arxiv.org/abs/2612.41181).",
        "",
        f"- Locked seed string: `{payload['locked_run']['seed_string']}`",
        f"- Locked `MASTER_SEED`: `{payload['locked_run']['seed']}`",
        f"- Episodes: `{N_PER_BRANCH}` `slip` + `{N_PER_BRANCH}` `hold` = `{TOTAL_EPISODES}` total; `TAU = {frac_str(TAU)}`",
        f"- `PREREG.md` digest pin: `{payload['prereg_sha256_pins']['PREREG.md']}`",
        "",
        "## Per-Branch and Overall Metrics (Exact Fractions)",
        "",
        "| Policy | `slip` success | `hold` success | Overall success | Clear count | Clear rate | `slip` clear rate | `hold` clear rate |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for p in POLICIES:
        m = metrics[p]
        lines.append(
            f"| `{p}` | `{m['slip_success']}` ({frac_pct(Fraction(m['slip_success']))}) "
            f"| `{m['hold_success']}` ({frac_pct(Fraction(m['hold_success']))}) "
            f"| `{m['overall_success']}` ({frac_pct(Fraction(m['overall_success']))}) "
            f"| `{m['clear_count']}/{TOTAL_EPISODES}` "
            f"| `{m['clear_rate']}` ({frac_pct(Fraction(m['clear_rate']))}) "
            f"| `{m['slip_clear_rate']}` ({frac_pct(Fraction(m['slip_clear_rate']))}) "
            f"| `{m['hold_clear_rate']}` ({frac_pct(Fraction(m['hold_clear_rate']))}) |"
        )

    lines.extend(
        [
            "",
            "## Sanity Checks",
            "",
            "| Check | Name | Verdict |",
            "|---|---|---|",
        ]
    )
    for key in ("S1", "S2", "S3", "S4"):
        s = sanity[key]
        lines.append(f"| `{key}` | `{s['name']}` | **{s['verdict']}** |")

    h1 = hyps["H1"]
    h2 = hyps["H2"]
    h3 = hyps["H3"]
    lines.extend(
        [
            "",
            "## Stress Hypotheses (Locked Seed, Single Run)",
            "",
            "| Hypothesis | Measured | Locked Cutoff | Verdict |",
            "|---|---|---|---|",
            f"| `H1` | gap=`{h1['overall_gap']}`, slip_gain=`{h1['slip_gain']}`, hold_loss=`{h1['hold_loss']}` "
            f"| gap<=`{frac_str(H1_MAX_OVERALL_GAP)}`, slip>=`{frac_str(H1_MIN_SLIP_GAIN)}`, hold>=`{frac_str(H1_MIN_HOLD_LOSS)}` "
            f"| **{h1['verdict']}** |",
            f"| `H2` | min_margin=`{h2['min_margin']}` (vs always_keep=`{h2['margin_vs_always_keep']}`, vs clear=`{h2['margin_vs_always_clear']}`) "
            f"| >=`{frac_str(H2_MIN_MARGIN)}` | **{h2['verdict']}** |",
            f"| `H3` | adv_diff=`{h3['advantage_diff']}` (vs shuf=`{h3['advantage_vs_shuffled']}`, vs always_keep=`{h3['advantage_vs_always_keep']}`) "
            f"| >=`{frac_str(H3_MIN_ADVANTAGE_DIFF)}` | **{h3['verdict']}** |",
            "",
            "## Calibration and Disjoint Audit Prior HELD Rates",
            "",
            f"- Calibration (`{cal['start_seed']}..{cal['end_seed']}`, n={cal['count']}): "
            f"H1=`{cal['held_counts']['H1']}/{cal['count']}` ({cal['held_pcts']['H1']}), "
            f"H2=`{cal['held_counts']['H2']}/{cal['count']}` ({cal['held_pcts']['H2']}), "
            f"H3=`{cal['held_counts']['H3']}/{cal['count']}` ({cal['held_pcts']['H3']}).",
            f"- Audit (`{aud['start_seed']}..{aud['end_seed']}`, n={aud['count']}): "
            f"H1=`{aud['held_counts']['H1']}/{aud['count']}` ({aud['held_pcts']['H1']}), "
            f"H2=`{aud['held_counts']['H2']}/{aud['count']}` ({aud['held_pcts']['H2']}), "
            f"H3=`{aud['held_counts']['H3']}/{aud['count']}` ({aud['held_pcts']['H3']}).",
            "",
        ]
    )
    return "\n".join(lines)


def render_audit_out(cal: dict, aud: dict) -> str:
    lines = [
        "mb-forget-stale-history prior HELD audit",
        f"calibration_seeds={cal['start_seed']}..{cal['end_seed']} n={cal['count']}",
        f"calibration_H1={cal['held_counts']['H1']}/{cal['count']} ({cal['held_rates']['H1']}, {cal['held_pcts']['H1']})",
        f"calibration_H2={cal['held_counts']['H2']}/{cal['count']} ({cal['held_rates']['H2']}, {cal['held_pcts']['H2']})",
        f"calibration_H3={cal['held_counts']['H3']}/{cal['count']} ({cal['held_rates']['H3']}, {cal['held_pcts']['H3']})",
        f"audit_seeds={aud['start_seed']}..{aud['end_seed']} n={aud['count']}",
        f"audit_H1={aud['held_counts']['H1']}/{aud['count']} ({aud['held_rates']['H1']}, {aud['held_pcts']['H1']})",
        f"audit_H2={aud['held_counts']['H2']}/{aud['count']} ({aud['held_rates']['H2']}, {aud['held_pcts']['H2']})",
        f"audit_H3={aud['held_counts']['H3']}/{aud['count']} ({aud['held_rates']['H3']}, {aud['held_pcts']['H3']})",
        "",
    ]
    return "\n".join(lines)


def build_artifacts(out_dir: Path) -> None:
    prereg_path = SCRIPT_DIR / "PREREG.md"
    prereg_digest = _file_digest(prereg_path)

    locked_metrics = run_seed(MASTER_SEED, tau=TAU, n_per_branch=N_PER_BRANCH)
    locked_sanity = run_sanity_checks(MASTER_SEED)
    locked_hyps = evaluate_hypotheses(locked_metrics)
    cal_batch = run_seed_batch(CAL_SEED_START, CAL_SEED_COUNT)
    aud_batch = run_seed_batch(AUDIT_SEED_START, AUDIT_SEED_COUNT)

    payload = {
        "experiment": "mb-forget-stale-history",
        "toy_only_notice": "Toy only, not a paper reproduction.",
        "source_paper": "https://arxiv.org/abs/2612.41181",
        "prereg_sha256_pins": {
            "PREREG.md": prereg_digest,
        },
        "config": {
            "n_per_branch": N_PER_BRANCH,
            "total_episodes": TOTAL_EPISODES,
            "tau": frac_str(TAU),
        },
        "locked_run": {
            "seed_string": MASTER_SEED_STRING,
            "seed": MASTER_SEED,
            "metrics": {p: locked_metrics[p].to_dict() for p in POLICIES},
            "sanity": locked_sanity,
            "hypotheses": locked_hyps,
        },
        "calibration_batch": cal_batch,
        "audit_batch": aud_batch,
    }

    (out_dir / "results.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out_dir / "RESULTS.md").write_text(render_results_md(payload), encoding="utf-8")
    (out_dir / "audit.out").write_text(render_audit_out(cal_batch, aud_batch), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--out", required=False, default=None)
    try:
        ns, extra = parser.parse_known_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2
    if extra:
        return _deny_out(f"unexpected args: {' '.join(extra)}")
    if ns.out is None:
        return _deny_out("missing required --out")

    out_dir, err = validate_out_dir(ns.out)
    if err is not None or out_dir is None:
        return _deny_out(err or "invalid --out")

    build_artifacts(out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
