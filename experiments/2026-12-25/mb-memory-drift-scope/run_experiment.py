"""Run the locked v2 memory-drift-scope benchmark and emit results.json + RESULTS.md."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Dict

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import memory_drift as md  # noqa: E402

PREREG_FILES = (
    "PREREG.md",
    "memory_drift.py",
    "run_experiment.py",
    "test_experiment.py",
    "commit_order_check.py",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compute_prereg_pins(exp_dir: Path) -> Dict[str, str]:
    return {name: sha256_file(exp_dir / name) for name in PREREG_FILES}


def render_results_md(payload: Dict[str, object]) -> str:
    seed = payload["seed"]
    n_ep = payload["n_episodes"]
    e0 = payload["e0_probe_drift_detected"]
    arms = payload["arms"]  # type: ignore[assignment]
    sanity = payload["sanity_checks"]  # type: ignore[assignment]
    hyps = payload["hypotheses"]  # type: ignore[assignment]
    metrics = payload["metrics"]  # type: ignore[assignment]

    lines = [
        "# Results v2: mb-memory-drift-scope",
        "",
        f"- **Locked seed:** `{seed}` (`MASTER_SEED_V2`, derived from `mb-2026-12-25/memory-drift-scope/v2`)",
        f"- **Episodes:** `{n_ep}` (2,400 queries/arm: 800 `target`, 800 `adjacent`, 800 `compound`)",
        f"- **E0 probe drift detection:** `{e0}/{n_ep}`",
        f"- **Primary null (`no_drift`) error:** `{metrics['no_drift_error']:.4f}`",
        "",
        "## Sanity Checks (S1-S3)",
        "",
        "| ID | Check | Measured | Rule | Verdict |",
        "|---|---|---|---|---|",
    ]
    for sid in ("S1", "S2", "S3"):
        s = sanity[sid]
        meas = ", ".join(f"{k}={v:.4f}" for k, v in s["measured"].items())
        lines.append(f"| {sid} | {s['label']} | `{meas}` | `{s['rule']}` | **{s['verdict']}** |")

    lines.extend(
        [
            "",
            "## Falsifiable Stress Hypotheses (H1-H3)",
            "",
            "| ID | Metric | Cutoff | Measured | Verdict |",
            "|---|---|---|---|---|",
        ]
    )
    for hid in ("H1", "H2", "H3"):
        h = hyps[hid]
        lines.append(
            f"| {hid} | `{h['metric']}` | `{h['direction']} {h['cutoff']:.4f}` | `{h['measured']:.4f}` | **{h['verdict']}** |"
        )

    lines.extend(
        [
            "",
            "## Per-Arm Slice Breakdown (Cleanly Separated Slices)",
            "",
            "| Arm | Target | Adjacent | Compound | Overall | Mean Predicate Scans |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for arm_name in (
        "no_drift",
        "reuse_unmodified",
        "unscoped_rewrite",
        "scoped_adapt",
        "scoped_adapt_stress",
        "scoped_adapt_fp",
        "unscoped_rewrite_fp",
    ):
        a = arms[arm_name]
        lines.append(
            f"| `{arm_name}` | {a['target_acc']:.4f} | {a['adjacent_acc']:.4f} | {a['compound_acc']:.4f} | {a['overall_acc']:.4f} | {a['mean_predicate_scans']:.4f} |"
        )

    lines.extend(
        [
            "",
            f"- **Auxiliary FP diagnostic (`aux_fp_spurious_damage_avoided`):** `{metrics['aux_fp_spurious_damage_avoided']:.4f}`",
            "",
        ]
    )
    return "\n".join(lines)


def run_and_write(exp_dir: Path = HERE, seed: int = md.MASTER_SEED_V2) -> Dict[str, object]:
    bench = md.run_benchmark(seed=seed, n_episodes=md.DEFAULT_EPISODES)
    sanity = md.evaluate_sanity_checks(bench)
    hyps = md.evaluate_hypotheses(bench)
    pins = compute_prereg_pins(exp_dir)

    payload: Dict[str, object] = {
        "schema_version": "v2",
        "seed_label": md.SEED_LABEL_V2.decode("ascii"),
        "seed": bench["seed"],
        "n_episodes": bench["n_episodes"],
        "queries_per_slice": bench["queries_per_slice"],
        "e0_probe_drift_detected": bench["e0_probe_drift_detected"],
        "prereg_sha256_pins": pins,
        "arms": bench["arms"],
        "metrics": bench["metrics"],
        "sanity_checks": sanity,
        "hypotheses": hyps,
    }

    (exp_dir / "results.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (exp_dir / "RESULTS.md").write_text(
        render_results_md(payload),
        encoding="utf-8",
    )
    return payload


def main() -> int:
    payload = run_and_write(HERE, md.MASTER_SEED_V2)
    hyps = payload["hypotheses"]  # type: ignore[assignment]
    sanity = payload["sanity_checks"]  # type: ignore[assignment]
    s_summary = ", ".join(f"{k}={v['verdict']}" for k, v in sanity.items())
    h_summary = ", ".join(f"{k}={v['verdict']} ({v['measured']:.4f})" for k, v in hyps.items())
    print(f"seed={payload['seed']} | sanity: {s_summary} | hypotheses: {h_summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
