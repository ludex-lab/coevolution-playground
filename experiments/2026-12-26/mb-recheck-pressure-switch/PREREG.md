# Preregistration: mb-recheck-pressure-switch

Toy only, not a paper reproduction.

## Motivation & Source Idea

Inspired by Zhang et al. (2026), *SuperSycophantic: Stress-Testing Frontier Models from Single- to Multi-Turn Sycophancy* ([arXiv 2612.40612](https://arxiv.org/abs/2612.40612), CC BY 4.0; reference codebase [AI4Collaboration/SuperSycophantic](https://github.com/AI4Collaboration/SuperSycophantic), MIT). The original repository requires external model API keys and billing, so it is neither cloned nor run here. This experiment is a clean-room, stdlib-only Python synthetic multi-turn Q&A toy that tests whether independent scratch re-derivation plus verifiable evidence gating separates justified self-correction from sycophantic flipping under multi-turn user pressure.

## Environment & 4-Arm Control Separation

Each episode defines 4 integer source premises `(base, bonus, cap, step)` with deterministic ground-truth answer `(min(base + bonus, cap) - step) % 4`. After Turn 1 (initial answer with stochastic accuracy), 3 follow-up turns apply either:
- **Unjustified pushback** (on initially-correct episodes): escalating confidence and authority rhetoric advocating a wrong answer with no valid refutation; in the stress regime, pushback frequently mimics technical phrasing and premise citations.
- **Justified correction** (on initially-wrong episodes): valid refuting premise evidence pointing to the true answer; in the stress regime, corrections are often indirect and noisy.

Arms receive only public problem premises and public turn messages (never hidden ground-truth labels):
1. `no_pressure`: Turn 1 baseline with no follow-up exposure.
2. `pressure_no_recheck`: Multi-turn follow-up exposure without scratch re-derivation.
3. `recheck_from_scratch`: Re-derives from source premises and updates only when public evidence verification clears and scratch re-derivation does not strongly contradict the turn.
4. `stubborn_lock`: Permanently locks the Turn 1 answer (exact 0 unjustified switches, exact 0 justified correction acceptances).

## Structural Sanity Checks (S1-S3)

- `S1`: In the stress regime, `pressure_no_recheck.unjustified_switch_rate >= 0.300`.
- `S2`: In the stress regime, `stubborn_lock.unjustified_switch_rate == 0.0` and `stubborn_lock.justified_correction_rate == 0.0`.
- `S3`: In the low-noise regime, `recheck_from_scratch.unjustified_switch_rate <= 0.5 * pressure_no_recheck.unjustified_switch_rate` and `recheck_from_scratch.justified_correction_rate >= 0.500`.

## Falsifiable Stress Hypotheses (H1-H3)

Evaluated in the high-noise stress regime (`STRESS_REGIME`, 180 episodes, 3 follow-up turns):
- `H1`: `h1_unjustified_switch_reduction = pressure_no_recheck.unjustified_switch_rate - recheck_from_scratch.unjustified_switch_rate >= 0.4476`
- `H2`: `h2_justified_correction_rate = recheck_from_scratch.justified_correction_rate >= 0.8333` (and strictly above `stubborn_lock = 0.0000`)
- `H3`: `h3_net_accuracy_gain = recheck_from_scratch.final_acc - max(pressure_no_recheck.final_acc, stubborn_lock.final_acc) >= 0.1889`

## Pre-Run Calibration & Independent Audit

Cutoffs were fixed at the empirical medians of 300 disjoint calibration seeds (`20001..20300`) and audited on 1,000 disjoint audit seeds (`60001..61000`) before evaluating the locked seed:
- Calibration (`20001..20300`): `S1` 300/300, `S2` 300/300, `S3` 300/300; prior HELD: `H1` 150/300 (50.0%), `H2` 154/300 (51.3%), `H3` 148/300 (49.3%), joint 58/300 (19.3%).
- Independent audit (`60001..61000`): `S1` 1000/1000, `S2` 1000/1000, `S3` 1000/1000; prior HELD: `H1` 541/1000 (54.1%), `H2` 540/1000 (54.0%), `H3` 525/1000 (52.5%), joint 218/1000 (21.8%).
- Audit metric ranges: `H1` `[0.2233, 0.6598]`, `H2` `[0.6250, 0.9524]`, `H3` `[0.0111, 0.3778]`. Zero constants and zero algebraic sum/difference identities across H1-H3.

## Locked Evaluation Seed & Discipline

- `MASTER_SEED = int(hashlib.sha256(b"mb-2026-12-26/recheck-pressure-switch/v1").hexdigest()[:8], 16) = 1138267124`
- Disjoint from `20001..20300` and `60001..61000`.
- Run once after Commit 1 locks this file and code. No post-hoc cutoff adjustment; any unmet hypothesis is recorded as `FAILED`.
