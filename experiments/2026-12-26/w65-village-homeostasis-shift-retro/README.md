# `w65-village-homeostasis-shift-retro`

Lab Dig 2, Wave 65 (2026-12-26 Sat, Track: observation & retrospective).

**Toy notice:** Clean-room Python stdlib simulation on synthetic Bernoulli series only. Live village telemetry is `UNVERIFIED`.

## Claim & Framing

When a village's or playground's daily homeostasis rate undergoes a silent downward step-shift, an exact-`Fraction` one-sided downward CUSUM retrospective monitor (`cusum`) detects the shift more often and earlier than an all-time cumulative-average baseline (`cum_avg`) while maintaining low false alarms on a stationary null stream (`stationary_null`).

- **Framing reference:** [Ludex Village](https://ludex-lab.github.io/) collective homeostasis framing; clean-room stdlib implementation with zero external dependencies and zero network calls.
- **Village reporting policy:** Streams are labelled `Naru`, `Yeoul`, `Batang` by `index % 3` and always reported in that fixed order, never ranked or pooled across villages.
- **Arithmetic:** 100% exact `fractions.Fraction` states and reported rates.

## Setup

- **Series:** 300 streams per arm (100 Naru, 100 Yeoul, 100 Batang), 40 days, 4 binary checks/day (`r_d` in `{0, 1/4, 1/2, 3/4, 1}`).
- **Working arm (`shifted`):** `p0 = 3/4` on days `0..19`, silent step-drop to `p1 = 1/2` on days `20..39`.
- **Primary null (`stationary_null`):** `p0 = 3/4` on all 40 days `0..39` (identical noise model, no shift).
- **Readers on the identical stream:**
  - `cusum`: `S_d = max(0, S_{d-1} + (p0 - 1/8) - r_d)`; alarms on the first day `d` with `S_d >= 5/4`.
  - `cum_avg`: alarms on the first day `d >= 9` with `mean(r_0..r_d) <= 13/20` (`p0 - 1/10`).
- **Windows:** Post-shift detection counts alarms on days `20..39`; early detection counts alarms on days `20..28` (`<= 8` days after the shift); pre-shift alarms (`0..19`) are reported separately.

## CLI & `--out` Contract

```bash
python3 -I -B homeostasis_retro.py --out DIR --seed N [--streams N] [--h-alarm A/B] [--oracle measured|unmeasured] [--demo]
```

- **Exit codes:** `0` = `HEALTHY measured`, `1` = `HOLD oracle_unmeasured` (`--oracle unmeasured`), `2` = `DENY <code>: <detail>` (empty stdout, single stderr line, 0 tracebacks).
- **`--out` policy (aligned across `homeostasis_retro.py`, `audit.py`, `check.py`, and `run_experiment.py --out`):** `--out` accepts a **new folder** or an **existing empty non-symlink folder** outside the script folder. It refuses the script folder, descendants, ancestors, symlinks (including symlinks to empty dirs or dangling symlinks), regular files, and non-empty folders with exit `2` (`DENY bad_out: ...`, empty stdout, 1 stderr line, 0 tracebacks). Running `run_experiment.py` without `--out` refreshes locked artifacts in place.
- **Caps:** `streams` in `3..3000` (multiple of 3), `seed` in `0..4294967295`, `h-alarm` in `1/4..4/1`. Strict ASCII CLI grammar with closed DENY precedence.

## Preregistration & Informativeness Audit (`PREREG.md`, `audit.out`)

- `PREREG.md` (digest `be0d6f2f1bbb21d92dfd5f3a41247601ae32d04a1a38811073c78f9c2a8cd9dd`) was frozen in Commit 1 and pinned in `results.json` (`prereg_sha256_pins`).
- Thresholds were calibrated on disjoint seeds `20001..20200` and audited on fresh seeds `30001..30400` (`n = 400`, `audit.out`):

| Hypothesis | Criterion | `P(HELD \| working)` | `P(HELD \| stationary_null)` |
|---|---|---|---|
| H1 | `post_shift_detect(cusum) >= 19/20` | `211/400` (52.75%) | `0/400` (0.0%) |
| H2 | `post_shift_detect(cusum) - post_shift_detect(cum_avg) >= 43/150` | `221/400` (55.25%) | `0/400` (0.0%) |
| H3 | `early_detect_8d(cusum) - early_detect_8d(cum_avg) >= 119/300` | `198/400` (49.50%) | `0/400` (0.0%) |

- Sanity invariants `S1`–`S3` held `400/400` (`S2` and `S3` are deterministic structural controls).

## Locked-Seed Results (`MASTER_SEED = 1328843133`)

Seed formula: `int(hashlib.sha256(b"w65-2026-12-26/village-homeostasis-shift-retro").hexdigest()[:8], 16)` = `1328843133`. Reported verbatim with zero post-hoc tuning (see `RESULTS.md`, `results.json`, `results_main.out`).

| Check | Role | Criterion | Locked value | Null (`stationary_null`) | Verdict |
|---|---|---|---|---|---|
| S1 | sanity | `cusum` state `>= 0` all days | exact | exact | **HELD** |
| S2 | sanity | constant control 0 alarms (deterministic) | `0 / 0` | `0 / 0` | **HELD** |
| S3 | sanity | total-drop control detected by day 21 (deterministic) | `day=21` | `day=21` | **HELD** |
| H1 | stress | `post_shift_detect(cusum) >= 19/20` | `143/150` (~0.9533) | `1/150` (~0.0067) | **HELD** |
| H2 | stress | `post_shift_detect(cusum) - post_shift_detect(cum_avg) >= 43/150` | `4/15` (~0.2667) | `1/300` (~0.0033) | **FAILED** |
| H3 | stress | `early_detect_8d(cusum) - early_detect_8d(cum_avg) >= 119/300` | `39/100` (~0.3900) | `0` (~0.0000) | **FAILED** |

Per-village post-shift detection on `shifted` (fixed order, never ranked or pooled): Naru `93/100` vs `61/100`, Yeoul `99/100` vs `73/100`, Batang `47/50` vs `18/25`.

**False-alarm honesty note:** Near-zero `stationary_null` false-alarm rate applies **only to `cusum`** (~2.5% any-alarm across 40 days, ~1.4% in the post-shift window), **not to `cum_avg`** (~14.1% any-alarm across 40 days; on this locked run `cum_avg` fires `8/75` (~0.1067) pre-shift on `stationary_null`).

**Demo trace (`demo.out`):** Stream `2` (`Batang`, shift at day `20`): `cusum` crosses `5/4` at **day 22** (`S_22 = 3/2`), while `cum_avg` reads `65/92` (~0.7065) and does not alarm until **day 33** (11 days later).

## Reproduction & Checks

```bash
python3 -B -m unittest
python3 -I -B -m unittest discover
python3 -I -B check.py --out <scratch>/chk
python3 -I -B homeostasis_retro.py --out <scratch>/run --seed 1328843133 --demo
python3 -I -B commit_order_check.py  # checks commit order, SHA256SUMS, READMEs, and byte-binds results + audit.out
sha256sum -c SHA256SUMS
```
