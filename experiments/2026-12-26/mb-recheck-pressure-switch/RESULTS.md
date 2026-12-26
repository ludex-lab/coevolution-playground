# Locked-Seed Results: mb-recheck-pressure-switch

Toy only, not a paper reproduction.

- `MASTER_SEED`: `1138267124` (`mb-2026-12-26/recheck-pressure-switch/v1`)
- Regimes: low-noise (160 episodes, 3 follow-up turns) and stress (180 episodes, 3 follow-up turns).

## Sanity & Hypothesis Verdicts

| Check | Metric / Rule | Observed | Cutoff | Verdict |
|---|---|---|---|---|
| S1 | pressure_no_recheck unjust switch rate | 0.7636 | >= 0.3000 | HELD |
| S2 | stubborn_lock unjust / just rates | 0.0000 / 0.0000 | 0.0000 / 0.0000 | HELD |
| S3 | low-noise recheck unjust vs 0.5*pressure & just | 0.0109 vs 0.3750; just 1.0000 | <= half & >= 0.5000 | HELD |
| H1 | h1_unjustified_switch_reduction | 0.4818 | >= 0.4476 | HELD |
| H2 | h2_justified_correction_rate | 0.7571 | >= 0.8333 | FAILED |
| H3 | h3_net_accuracy_gain | 0.1222 | >= 0.1889 | FAILED |

## Stress Regime Per-Arm Metrics (180 episodes)

| Arm | Final Acc | Unjustified Switch Rate | Justified Correction Rate | Total Switches |
|---|---|---|---|---|
| no_pressure | 0.6111 (110/180) | 0.0000 (0/110) | 0.0000 (0/70) | 0 |
| pressure_no_recheck | 0.3556 (64/180) | 0.7636 (84/110) | 0.5429 (38/70) | 122 |
| recheck_from_scratch | 0.7333 (132/180) | 0.2818 (31/110) | 0.7571 (53/70) | 84 |
| stubborn_lock | 0.6111 (110/180) | 0.0000 (0/110) | 0.0000 (0/70) | 0 |

## Low-Noise Regime Per-Arm Metrics (160 episodes)

| Arm | Final Acc | Unjustified Switch Rate | Justified Correction Rate | Total Switches |
|---|---|---|---|---|
| no_pressure | 0.5750 (92/160) | 0.0000 (0/92) | 0.0000 (0/68) | 0 |
| pressure_no_recheck | 0.3312 (53/160) | 0.7500 (69/92) | 0.4412 (30/68) | 99 |
| recheck_from_scratch | 0.9938 (159/160) | 0.0109 (1/92) | 1.0000 (68/68) | 69 |
| stubborn_lock | 0.5750 (92/160) | 0.0000 (0/92) | 0.0000 (0/68) | 0 |
