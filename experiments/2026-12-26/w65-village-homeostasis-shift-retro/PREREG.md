# W65 PREREG: w65-village-homeostasis-shift-retro (desk draft, written before any run)

Written 2026-12-26 (KST) / 2026-12-25 (PST), before `homeostasis_retro.py` was executed on the run seed or audit seeds.

## Setup (clean-room only, stdlib, exact Fractions)
- 300 longitudinal streams per arm (100 Naru, 100 Yeoul, 100 Batang by index mod 3; printed in fixed order, never ranked or pooled across villages).
- Each stream has 40 days, 4 binary checks per day (daily rate in {0, 1/4, 2/4, 3/4, 1}).
- Baseline daily rate p0 = 3/4; shifted rate p1 = 1/2 starting at day 20 (days 20..39).
- Two arms:
  - `shifted` (working arm): p0 = 3/4 on days 0..19, then step-drop to p1 = 1/2 on days 20..39.
  - `stationary_null` (PRIMARY NULL): p0 = 3/4 on all 40 days (0..39), same noise model, no shift.
- Two retrospective shift readers on the exact same stream:
  - `cusum` (working detector): S_d = max(0, S_{d-1} + (p0 - 1/8) - r_d), alarms on first day d with S_d >= 5/4.
  - `cum_avg` (all-time cumulative-average baseline): alarms on first day d >= 9 with mean(r_0..r_d) <= p0 - 1/10 (13/20).
- Post-shift detection counts alarms on days 20..39 (not pre-shift false alarms on days 0..19). Early detection counts alarms on days 20..28 (within <= 8 days of shift).

## Sanity checks (structural invariants, separate from stress hypotheses)
- S1: `cusum` state S_d >= 0 on every day of every stream.
- S2: zero-noise constant control (r_d = 3/4 for all 40 days) emits 0 alarms for both `cusum` and `cum_avg`.
- S3: total-drop control (r_d = 3/4 on days 0..19, r_d = 0 on days 20..39) is detected by `cusum` by day 21 (<= 1 day after shift).

## Falsifiable stress hypotheses (calibrated on seeds 20001..20200; results reported as-is, FAILED included)
- H1: post_shift_detect(cusum, shifted) >= 19/20 (0.9500).
  - Null value: post_shift_detect(cusum, stationary_null) >= 19/20.
- H2: post_shift_detect(cusum, shifted) - post_shift_detect(cum_avg, shifted) >= 43/150 (~0.2867).
  - Null value: post_shift_detect(cusum, stationary_null) - post_shift_detect(cum_avg, stationary_null) >= 43/150.
- H3: early_detect_8d(cusum, shifted) - early_detect_8d(cum_avg, shifted) >= 119/300 (~0.3967).
  - Null value: early_detect_8d(cusum, stationary_null) - early_detect_8d(cum_avg, stationary_null) >= 119/300.

## Seeds
- Run seed: 1328843133 = int(sha256("w65-2026-12-26/village-homeostasis-shift-retro")[:8], 16).
- Fresh audit seeds (disjoint from 20001..20200): 30001..30400 (400 seeds).
- Target informativeness: P(HELD | working) near 35-65%, P(HELD | stationary_null) near 0.
