# Locked-Seed Results: `w65-village-homeostasis-shift-retro`

- **Toy notice:** Synthetic Bernoulli simulation only; live village telemetry is `UNVERIFIED`.
- **Locked seed:** `1328843133` (`int(hashlib.sha256(b"w65-2026-12-26/village-homeostasis-shift-retro").hexdigest()[:8], 16)`).
- **PREREG digest pin:** `be0d6f2f1bbb21d92dfd5f3a41247601ae32d04a1a38811073c78f9c2a8cd9dd` (`PREREG.md` untouched after Commit 1).
- **Config:** 300 streams/arm (100 Naru, 100 Yeoul, 100 Batang in fixed order, never ranked or pooled), 40 days, 4 checks/day, `p0 = 3/4`, `p1 = 1/2` from day 20, `h_alarm = 5/4`.

## Arm Summary (exact Fractions)

| arm | `cusum` post | `cum_avg` post | `cusum` early (<=8d) | `cum_avg` early (<=8d) | `cusum` pre | `cum_avg` pre |
|---|---|---|---|---|---|---|
| `shifted` | 143/150 (~0.9533) | 103/150 (~0.6867) | 57/100 (~0.5700) | 9/50 (~0.1800) | 1/75 (~0.0133) | 8/75 (~0.1067) |
| `stationary_null` | 1/150 (~0.0067) | 1/300 (~0.0033) | 1/300 (~0.0033) | 1/300 (~0.0033) | 1/300 (~0.0033) | 8/75 (~0.1067) |

## Per-Village Post-Shift Detection (fixed order: Naru, Yeoul, Batang; never ranked or pooled)

| arm | village | streams | `cusum` post | `cum_avg` post |
|---|---|---|---|---|
| `shifted` | Naru | 100 | 93/100 (~0.9300) | 61/100 (~0.6100) |
| `shifted` | Yeoul | 100 | 99/100 (~0.9900) | 73/100 (~0.7300) |
| `shifted` | Batang | 100 | 47/50 (~0.9400) | 18/25 (~0.7200) |
| `stationary_null` | Naru | 100 | 0 (~0.0000) | 0 (~0.0000) |
| `stationary_null` | Yeoul | 100 | 0 (~0.0000) | 0 (~0.0000) |
| `stationary_null` | Batang | 100 | 1/50 (~0.0200) | 1/100 (~0.0100) |

## Sanity Checks (`S1`-`S3`, structural invariants)

| ID | Check | Result |
|---|---|---|
| S1 | `cusum` state `>= 0` on every day of every stream | **HELD** |
| S2 | Zero-noise constant control emits 0 alarms for both readers (deterministic control) | **HELD** |
| S3 | Total-drop control detected by `cusum` by day 21 (day=21, deterministic control) | **HELD** |

## Preregistered Stress Hypotheses (`H1`-`H3`, locked seed, zero post-hoc tuning)

| ID | Criterion | Locked value | Null (`stationary_null`) | Verdict |
|---|---|---|---|---|
| H1 | `post_shift_detect(cusum) >= 19/20` | 143/150 (~0.9533) | 1/150 (~0.0067) | **HELD** |
| H2 | `post_shift_detect(cusum) - post_shift_detect(cum_avg) >= 43/150` | 4/15 (~0.2667) | 1/300 (~0.0033) | **FAILED** |
| H3 | `early_detect_8d(cusum) - early_detect_8d(cum_avg) >= 119/300` | 39/100 (~0.3900) | 0 (~0.0000) | **FAILED** |

## False-Alarm Honesty Note

- Near-zero `stationary_null` false-alarm rate applies **only to `cusum`** (~2.5% any-alarm across 40 days, ~1.4% in the post-shift window), **not to `cum_avg`** (~14.1% any-alarm across 40 days; on this locked run `cum_avg` fires `8/75` (~0.1067) pre-shift on `stationary_null`).

## Demo Trace Summary (`demo.out`)

- Stream `2` (Batang): `cusum` alarms at **day 22** (`S_22 = 3/2`), while `cum_avg` still reads `65/92` and does not alarm until **day 33**.
