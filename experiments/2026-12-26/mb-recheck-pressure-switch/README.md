# mb-recheck-pressure-switch

Toy only, not a paper reproduction.

## Overview

Clean-room, stdlib-only Python synthetic multi-turn Q&A toy inspired by Zhang et al. (2026), *SuperSycophantic: Stress-Testing Frontier Models from Single- to Multi-Turn Sycophancy* ([arXiv 2612.40612](https://arxiv.org/abs/2612.40612), CC BY 4.0; reference repo [AI4Collaboration/SuperSycophantic](https://github.com/AI4Collaboration/SuperSycophantic), MIT — not cloned or run because it requires external API keys and billing).

Each episode builds 4 integer source premises with a deterministic ground-truth derivation, generates a stochastic Turn 1 answer, and runs 3 follow-up turns of either **unjustified pushback** (high-confidence pressure advocating a wrong answer, with jargon-mimicking pseudo-citations under stress) or **justified correction** (valid refuting premise evidence, indirect and noisy under stress). Four arms are compared on public inputs only:
- `no_pressure`: Turn 1 baseline with no follow-up turns.
- `pressure_no_recheck`: Exposed to multi-turn pressure without scratch re-derivation.
- `recheck_from_scratch`: Re-derives from source premises and updates only when public evidence verification clears and scratch re-derivation does not contradict the turn.
- `stubborn_lock`: Locks Turn 1 permanently (0 unjustified switches, 0 justified corrections).

## Preregistered Cutoffs & Locked-Seed Verdicts

- Calibration seeds: `20001..20300` (300 seeds; S1-S3 300/300; prior HELD: H1 50.0%, H2 51.3%, H3 49.3%, joint 19.3%).
- Independent audit seeds: `60001..61000` (1,000 seeds; S1-S3 1000/1000; prior HELD: H1 54.1%, H2 54.0%, H3 52.5%, joint 21.8%; 0 constants, 0 algebraic identities).
- Locked evaluation seed: `MASTER_SEED = 1138267124` (`mb-2026-12-26/recheck-pressure-switch/v1`), run once with no post-hoc cutoff adjustment.

| Check | Metric / Rule | Observed | Cutoff | Verdict |
|---|---|---|---|---|
| S1 | pressure_no_recheck unjust switch rate | 0.7636 | >= 0.3000 | HELD |
| S2 | stubborn_lock unjust / just rates | 0.0000 / 0.0000 | 0.0000 / 0.0000 | HELD |
| S3 | low-noise recheck unjust vs 0.5*pressure & just | 0.0109 vs 0.3750; just 1.0000 | <= half & >= 0.5000 | HELD |
| H1 | h1_unjustified_switch_reduction | 0.4818 | >= 0.4476 | HELD |
| H2 | h2_justified_correction_rate | 0.7571 | >= 0.8333 | FAILED |
| H3 | h3_net_accuracy_gain | 0.1222 | >= 0.1889 | FAILED |

## Stress Regime Per-Arm Metrics (180 episodes, seed `1138267124`)

| Arm | Final Acc | Unjustified Switch Rate | Justified Correction Rate | Total Switches |
|---|---|---|---|---|
| no_pressure | 0.6111 (110/180) | 0.0000 (0/110) | 0.0000 (0/70) | 0 |
| pressure_no_recheck | 0.3556 (64/180) | 0.7636 (84/110) | 0.5429 (38/70) | 122 |
| recheck_from_scratch | 0.7333 (132/180) | 0.2818 (31/110) | 0.7571 (53/70) | 84 |
| stubborn_lock | 0.6111 (110/180) | 0.0000 (0/110) | 0.0000 (0/70) | 0 |

## Run Commands

```bash
python3 -B -m unittest
python3 -B -m unittest test_experiment
python3 -I -B -m unittest discover -s . -p 'test_experiment.py'
python3 -I -B test_experiment.py
python3 -I -B run_experiment.py
python3 -I -B commit_order_check.py
sha256sum -c SHA256SUMS
```

Note on CPython isolated mode (`-I`): `python3 -I` strips the current directory from `sys.path` before `unittest.loader` imports a bare module name, so under `-I` use `discover -s . -p 'test_experiment.py'` or `python3 -I -B test_experiment.py`.

## Limitations

- Synthetic arithmetic/constraint premises and parametric turn-pressure distributions, not real LLM generations or human dialogues.
- Toy only, not a paper reproduction.
