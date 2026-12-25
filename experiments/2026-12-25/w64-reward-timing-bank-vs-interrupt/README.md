# W64: Reward Timing — Wave-End Banking vs Mid-Wave Interrupt

Clean-room Python stdlib simulation inspired by Gcores dev log `223934` (*Last Barricade*, `https://www.gcores.com/articles/223934`, published 2026-12-24 13:43 KST). Idea only; no game code, text, or assets copied.

## Question
When a wave auto-battler banks level-up upgrade cards for natural wave-end supply breaks instead of pausing combat on every card, does an HP-triggered manual break-glass open (`bank_manual`) recover survival better than both strict wave-end banking (`bank_only`) and a timing-blind random-open null (`random_open`) with a matched mid-wave interrupt budget?

## Arms (Exact `Fraction` Arithmetic, Same Seeded Wave Stream)
- `pause_now` (immediate-interrupt baseline): spends every card on the tick earned (0 delay, 1 mid-wave interrupt per card).
- `bank_only` (strict wave-end baseline): 0 mid-wave interrupts; spends banked cards at the supply station after tick 5 of each wave.
- `bank_manual` (working arm): banks cards, except opens the bank mid-wave (1 interrupt) whenever `banked > 0` and `hp <= h_crit` (default `18`); remaining cards spent at wave end.
- `random_open` (primary timing-blind null): opens banked cards mid-wave with probability `1/6` per tick when `banked > 0` (decoupled from HP, matched interrupt budget); remaining cards spent at wave end. `random_open_b` (`seed ^ 0x13131313`) supplies an independent null draw for H2.

## Locked-Seed Verdicts (`MASTER_SEED = 2647255954`, 300 Runs)

### Sanity Checks (Structural Invariants)
| check | rule | verdict |
|---|---|---|
| S1 | `bank_only` mid-wave interrupts == `0` | **HELD** |
| S2 | `pause_now` total card delay == `0` | **HELD** |
| S3 | card conservation (`earned == spent + unspent_dead`, all arms) | **HELD** |

### Stress Hypotheses (Calibrated on `20001..20200`; Zero Post-Hoc Adjustment)
| hypothesis | cutoff | locked value | null (`random_open`) | 400-seed audit working / null | verdict |
|---|---|---|---|---|---|
| H1 (`bank_manual - bank_only` clear) | `>= 4/15` (~0.2667) | `43/150` (~0.2867) | `9/50` (~0.1800) | 226/400 (56.5%) / 0/400 | **HELD** |
| H2 (`bank_manual - random_open` clear) | `>= 11/100` (0.1100) | `8/75` (~0.1067) | `1/150` (~0.0067) | 211/400 (52.75%) / 0/400 | **FAILED** |
| H3 (`gain_per_int(bank_manual)`) | `>= 127/2000` (0.0635) | `86/1257` (~0.0684) | `54/1309` (~0.0413) | 211/400 (52.75%) / 0/400 | **HELD** |

On the locked seed, `H2` misses its `11/100` cutoff by `1/300` (`8/75` vs `11/100`) and is recorded honestly as `FAILED`.

## Arm Summary (`MASTER_SEED = 2647255954`, 300 Runs)
| arm | clear rate | mid-wave interrupts / run | delay / card | earned / spent / unspent_dead |
|---|---|---|---|---|
| `pause_now` | `253/300` (~0.8433) | `119/4` (~29.7500) | `0` (~0.0000) | 8925 / 8925 / 0 |
| `bank_only` | `107/300` (~0.3567) | `0` (~0.0000) | `10213/4065` (~2.5124) | 4376 / 4065 / 311 |
| `bank_manual` | `193/300` (~0.6433) | `419/100` (~4.1900) | `13783/6904` (~1.9964) | 6904 / 6904 / 0 |
| `random_open` | `161/300` (~0.5367) | `1309/300` (~4.3633) | `9589/5834` (~1.6436) | 6017 / 5834 / 183 |

Village labels (`Naru`, `Yeoul`, `Batang`, 100 runs each by run index mod 3) are reported in fixed order in `RESULTS.md` and `results_main.out`, never ranked or pooled.

## Demo Trace (Run 0, Seed `2647255954`, `demo.out`)
- `pause_now`: **38** mid-wave card interrupts (`CLEARED`, `hp=29`, `dps=78`).
- `bank_only`: **0** mid-wave interrupts (`FALLEN` at `w1.t5`, `hp=-3`, `banked=2`).
- `bank_manual`: **9** mid-wave manual opens (`CLEARED`, `hp=32`, `dps=50`).

## Run & Verification Commands
```bash
python3 -I -B reward_timing.py --out ../_w64_out_main --seed 2647255954 --demo
python3 -I -B audit.py --out ../_w64_out_audit
python3 -I -B check.py --out ../_w64_out_check
python3 -B -m unittest
python3 -I -B -m unittest discover -s . -p 'test_experiment.py'
python3 -I -B commit_order_check.py
sha256sum -c SHA256SUMS
```

## Caveats & Scope
- Synthetic discrete-tick auto-battler simulation only; author live-game player telemetry from Gcores `223934` is unverified.
- Pure Python stdlib only (`fractions.Fraction`, `random`, `hashlib`, `json`, `unittest`); zero external packages.
