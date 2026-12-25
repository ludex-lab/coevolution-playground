# W64 Results: w64-reward-timing-bank-vs-interrupt

- Locked seed: `2647255954` (300 runs, `h_crit = 18`, `null_q = 1/6`)
- Source inspiration (idea only): `https://www.gcores.com/articles/223934`
- Fixtures: `fixtures=23 mismatches=0`

## Sanity Checks (S1-S3)

| check | rule | verdict |
|---|---|---|
| S1 | `bank_only mid_int == 0` | **HELD** |
| S2 | `pause_now delay == 0` | **HELD** |
| S3 | `card conservation all arms` | **HELD** |

## Stress Hypotheses (H1-H3, Exact Fractions)

| hypothesis | cutoff | locked value | null (`random_open`) | verdict |
|---|---|---|---|---|
| H1 (`bank_manual - bank_only`) | `>= 4/15` | `43/150` (~0.2867) | `9/50` (~0.1800) | **HELD** |
| H2 (`bank_manual - random_open`) | `>= 11/100` | `8/75` (~0.1067) | `1/150` (~0.0067) | **FAILED** |
| H3 (`gain_per_int(bank_manual)`) | `>= 127/2000` | `86/1257` (~0.0684) | `54/1309` (~0.0413) | **HELD** |

Note: `H2` misses its `11/100` (0.1100) cutoff by `1/300` (`8/75` = 0.1067) on the locked seed and is reported as `FAILED` with zero post-hoc adjustment.

## Arm Summary (300 Runs)

| arm | clear rate | mid-wave interrupts / run | delay / card | earned / spent / unspent_dead |
|---|---|---|---|---|
| `pause_now` | `253/300` (~0.8433) | `119/4` (~29.7500) | `0` (~0.0000) | 8925 / 8925 / 0 |
| `bank_only` | `107/300` (~0.3567) | `0` (~0.0000) | `10213/4065` (~2.5124) | 4376 / 4065 / 311 |
| `bank_manual` | `193/300` (~0.6433) | `419/100` (~4.1900) | `13783/6904` (~1.9964) | 6904 / 6904 / 0 |
| `random_open` | `161/300` (~0.5367) | `1309/300` (~4.3633) | `9589/5834` (~1.6436) | 6017 / 5834 / 183 |

Secondary null draw `random_open_b`: clear `163/300` (~0.5433), mid-wave interrupts/run `1297/300` (~4.3233).

## Per-Village Clear Rates (Fixed Order: Naru, Yeoul, Batang; Unranked)

| arm | Naru (100) | Yeoul (100) | Batang (100) |
|---|---|---|---|
| `pause_now` | `22/25` (~0.8800) | `81/100` (~0.8100) | `21/25` (~0.8400) |
| `bank_only` | `33/100` (~0.3300) | `9/25` (~0.3600) | `19/50` (~0.3800) |
| `bank_manual` | `13/20` (~0.6500) | `61/100` (~0.6100) | `67/100` (~0.6700) |
| `random_open` | `14/25` (~0.5600) | `12/25` (~0.4800) | `57/100` (~0.5700) |

## Demo Trace Summary (Run 0, Seed 2647255954)

- `pause_now`: **38** mid-wave card interrupts (`CLEARED`, hp=29, dps=78).
- `bank_only`: **0** mid-wave interrupts (`FALLEN` at `w1.t5`, hp=-3, banked=2).
- `bank_manual`: **9** mid-wave manual opens (`CLEARED`, hp=32, dps=50).

## Audit Priors (400 Fresh Seeds: 30001..30400)

```text
audit seeds 30001..30400 n=400 primary_null=random_open
S1 sanity_held=400/400
S2 sanity_held=400/400
S3 sanity_held=400/400
H1 P(HELD|working)=226/400 P(HELD|random_open_null)=0/400
H2 P(HELD|working)=211/400 P(HELD|random_open_null)=0/400
H3 P(HELD|working)=211/400 P(HELD|random_open_null)=0/400
```
