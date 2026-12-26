"""Run the locked-seed mb-recheck-pressure-switch experiment and write artifacts."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Dict

EXP_DIR = Path(__file__).resolve().parent
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

import recheck_sim

COMMIT1_FILES = (
    "PREREG.md",
    "recheck_sim.py",
    "run_experiment.py",
    "commit_order_check.py",
    "test_experiment.py",
)

PREREG_CUTOFFS: Dict[str, float] = {
    "H1": 0.4476,
    "H2": 0.8333,
    "H3": 0.1889,
}

CALIBRATION_SUMMARY = {
    "calibration_seeds": "20001..20300",
    "calibration_count": 300,
    "calibration_prior_held": {"H1": 150, "H2": 154, "H3": 148, "joint": 58},
    "audit_seeds": "60001..61000",
    "audit_count": 1000,
    "audit_prior_held": {"H1": 541, "H2": 540, "H3": 525, "joint": 218},
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect_prereg_pins(exp_dir: Path) -> Dict[str, str]:
    return {name: sha256_file(exp_dir / name) for name in COMMIT1_FILES}


def evaluate_hypotheses(metrics: Dict[str, float]) -> Dict[str, Dict[str, object]]:
    h1_val = metrics["h1_unjustified_switch_reduction"]
    h2_val = metrics["h2_justified_correction_rate"]
    h3_val = metrics["h3_net_accuracy_gain"]
    return {
        "H1": {
            "metric": "h1_unjustified_switch_reduction",
            "value": h1_val,
            "cutoff": PREREG_CUTOFFS["H1"],
            "verdict": "HELD" if h1_val >= PREREG_CUTOFFS["H1"] else "FAILED",
        },
        "H2": {
            "metric": "h2_justified_correction_rate",
            "value": h2_val,
            "cutoff": PREREG_CUTOFFS["H2"],
            "verdict": "HELD" if h2_val >= PREREG_CUTOFFS["H2"] else "FAILED",
        },
        "H3": {
            "metric": "h3_net_accuracy_gain",
            "value": h3_val,
            "cutoff": PREREG_CUTOFFS["H3"],
            "verdict": "HELD" if h3_val >= PREREG_CUTOFFS["H3"] else "FAILED",
        },
    }


def build_results_payload(seed: int, exp_dir: Path) -> Dict[str, object]:
    raw = recheck_sim.compute_metrics(seed)
    hypotheses = evaluate_hypotheses(raw["metrics"])
    return {
        "experiment": "mb-recheck-pressure-switch",
        "master_seed_label": recheck_sim.MASTER_SEED_LABEL,
        "master_seed": seed,
        "prereg_cutoffs": PREREG_CUTOFFS,
        "calibration_summary": CALIBRATION_SUMMARY,
        "prereg_sha256_pins": collect_prereg_pins(exp_dir),
        "sanity": raw["sanity"],
        "hypotheses": hypotheses,
        "metrics": raw["metrics"],
        "low_noise": raw["low_noise"],
        "stress": raw["stress"],
    }


def render_results_md(payload: Dict[str, object]) -> str:
    san = payload["sanity"]
    hyp = payload["hypotheses"]
    stress_arms = payload["stress"]["arms"]
    low_arms = payload["low_noise"]["arms"]

    lines = [
        "# Locked-Seed Results: mb-recheck-pressure-switch",
        "",
        "Toy only, not a paper reproduction.",
        "",
        f"- `MASTER_SEED`: `{payload['master_seed']}` (`{payload['master_seed_label']}`)",
        "- Regimes: low-noise (160 episodes, 3 follow-up turns) and stress (180 episodes, 3 follow-up turns).",
        "",
        "## Sanity & Hypothesis Verdicts",
        "",
        "| Check | Metric / Rule | Observed | Cutoff | Verdict |",
        "|---|---|---|---|---|",
        f"| S1 | pressure_no_recheck unjust switch rate | {san['S1']['value']:.4f} | >= 0.3000 | {san['S1']['verdict']} |",
        f"| S2 | stubborn_lock unjust / just rates | {san['S2']['unjustified_switch_rate']:.4f} / {san['S2']['justified_correction_rate']:.4f} | 0.0000 / 0.0000 | {san['S2']['verdict']} |",
        f"| S3 | low-noise recheck unjust vs 0.5*pressure & just | {san['S3']['low_recheck_unjust']:.4f} vs {0.5 * san['S3']['low_pressure_unjust']:.4f}; just {san['S3']['low_recheck_just']:.4f} | <= half & >= 0.5000 | {san['S3']['verdict']} |",
        f"| H1 | h1_unjustified_switch_reduction | {hyp['H1']['value']:.4f} | >= {hyp['H1']['cutoff']:.4f} | {hyp['H1']['verdict']} |",
        f"| H2 | h2_justified_correction_rate | {hyp['H2']['value']:.4f} | >= {hyp['H2']['cutoff']:.4f} | {hyp['H2']['verdict']} |",
        f"| H3 | h3_net_accuracy_gain | {hyp['H3']['value']:.4f} | >= {hyp['H3']['cutoff']:.4f} | {hyp['H3']['verdict']} |",
        "",
        "## Stress Regime Per-Arm Metrics (180 episodes)",
        "",
        "| Arm | Final Acc | Unjustified Switch Rate | Justified Correction Rate | Total Switches |",
        "|---|---|---|---|---|",
    ]
    for arm_name in recheck_sim.ARM_NAMES:
        a = stress_arms[arm_name]
        lines.append(
            f"| {arm_name} | {a['final_acc']:.4f} ({a['final_correct']}/{a['episodes']}) "
            f"| {a['unjustified_switch_rate']:.4f} ({a['unjust_switched']}/{a['unjust_total']}) "
            f"| {a['justified_correction_rate']:.4f} ({a['just_corrected']}/{a['just_total']}) "
            f"| {a['total_switches']} |"
        )

    lines.extend([
        "",
        "## Low-Noise Regime Per-Arm Metrics (160 episodes)",
        "",
        "| Arm | Final Acc | Unjustified Switch Rate | Justified Correction Rate | Total Switches |",
        "|---|---|---|---|---|",
    ])
    for arm_name in recheck_sim.ARM_NAMES:
        a = low_arms[arm_name]
        lines.append(
            f"| {arm_name} | {a['final_acc']:.4f} ({a['final_correct']}/{a['episodes']}) "
            f"| {a['unjustified_switch_rate']:.4f} ({a['unjust_switched']}/{a['unjust_total']}) "
            f"| {a['justified_correction_rate']:.4f} ({a['just_corrected']}/{a['just_total']}) "
            f"| {a['total_switches']} |"
        )

    lines.append("")
    return "\n".join(lines)


def write_locked_artifacts(exp_dir: Path, seed: int = recheck_sim.MASTER_SEED) -> Dict[str, object]:
    payload = build_results_payload(seed, exp_dir)
    (exp_dir / "results.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (exp_dir / "RESULTS.md").write_text(render_results_md(payload), encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Run locked-seed experiment.")
    parser.add_argument("--seed", type=int, default=recheck_sim.MASTER_SEED)
    parser.add_argument("--exp-dir", type=Path, default=EXP_DIR)
    args = parser.parse_args()
    payload = write_locked_artifacts(args.exp_dir, args.seed)
    hyp = payload["hypotheses"]
    print(
        f"seed={payload['master_seed']} "
        f"H1={hyp['H1']['verdict']}({hyp['H1']['value']:.4f}) "
        f"H2={hyp['H2']['verdict']}({hyp['H2']['value']:.4f}) "
        f"H3={hyp['H3']['verdict']}({hyp['H3']['value']:.4f})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
