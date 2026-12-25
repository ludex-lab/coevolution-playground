# W64 PREREG: w64-reward-timing-bank-vs-interrupt

Written 2026-12-25 (KST), prior to executing the locked run seed or audit seeds.

## Source & Clean-Room Scope
- Idea inspiration: Gcores dev log `223934` (*Last Barricade*, `https://www.gcores.com/articles/223934`, published 2026-12-24 13:43 KST).
- Clean-room Python stdlib simulation only; no external game assets, text, code, or third-party packages.

## Game-Loop Setup
- Default evaluation: 300 seeded runs per seed; each run has 8 waves x 6 ticks (48 ticks).
- Squad starts with `hp = 40`, `max_hp = 40`, `dps = 6`, `xp = 0`, `banked = 0`.
- Each tick spawns `threat = 4 + 2*w + uniform(0..4) + (11 with prob 1/4, rear-ambush spike)`.
- Squad clears `min(threat, dps)`, takes `threat - cleared` damage, falls if `hp <= 0`; otherwise earns `xp += cleared`.
- Every `20` xp grants 1 upgrade card: if `hp <= 20`, Mend (`+16 hp`, capped at `max_hp`); else Firepower (`+2 dps`).
- Runs carry village labels `Naru`, `Yeoul`, `Batang` by run index mod 3 in fixed order, never ranked or pooled.
- Four arms on the exact same seeded wave stream:
  - `pause_now` (immediate-interrupt baseline): spends every card on the tick earned (0 delay, 1 mid-wave interrupt per card).
  - `bank_only` (strict wave-end banking baseline): 0 mid-wave interrupts; spends banked cards at the supply station after tick 5 of each wave.
  - `bank_manual` (working arm): banks cards, except opens the bank mid-wave (1 interrupt) whenever `banked > 0` and `hp <= h_crit` (default `18`); remaining cards spent at wave end.
  - `random_open` (primary timing-blind null): banks cards, and on each tick with `banked > 0` opens the bank mid-wave with probability `1/6` (decoupled from `hp`, matched interrupt rate); remaining cards spent at wave end.
  - `random_open_b`: a second independent `random_open` draw (`seed ^ 0x13131313`), supplying the null value for H2 without self-subtraction.

## Sanity Checks (Structural Invariants)
- `S1`: `bank_only` mid-wave interrupts == `0`.
- `S2`: `pause_now` total card delay == `0`.
- `S3`: card conservation across every arm (`earned == spent + unspent_dead`).

## Falsifiable Stress Hypotheses (Exact Fraction Cutoffs)
Calibrated on disjoint calibration seeds `20001..20200`. No post-hoc cutoff adjustment; any failure is recorded honestly as `FAILED`.
- `H1`: `clear(bank_manual) - clear(bank_only) >= 4/15` (~0.2667).
  - Null value: `clear(random_open) - clear(bank_only) >= 4/15`.
- `H2`: `clear(bank_manual) - clear(random_open) >= 11/100` (0.1100).
  - Null value: `clear(random_open_b) - clear(random_open) >= 11/100`.
- `H3`: `(clear(bank_manual) - clear(bank_only)) / mid_int_per_run(bank_manual) >= 127/2000` (0.0635).
  - Null value: `(clear(random_open) - clear(bank_only)) / mid_int_per_run(random_open) >= 127/2000`.

## Seeds & Two-Commit Discipline
- Locked run seed: `2647255954 = int(sha256("w64-2026-12-25/reward-timing-bank-vs-interrupt")[:8], 16)`.
- Fresh audit seeds (disjoint from calibration seeds): `30001..30400` (400 seeds).
- Commit 1 contains only `PREREG.md`, code modules (`reward_timing.py`, `audit.py`, `check.py`, `run_experiment.py`, `commit_order_check.py`, `test_experiment.py`), 23 `fixtures/*.args`, and 23 `pinned/*.out`.
- Commit 2 adds locked-seed results (`results.json`, `RESULTS.md`, `results_main.out`, `demo.out`, `audit.out`, `check.out`), `README.md`, plus `SHA256SUMS`.
- Every Commit 1 file digest is pinned inside `results.json` under `prereg_sha256_pins` and verified by `commit_order_check.py`.
