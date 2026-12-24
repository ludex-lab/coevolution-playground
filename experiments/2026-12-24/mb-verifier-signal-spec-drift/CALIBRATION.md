# CALIBRATION v3: mb-verifier-signal-spec-drift

Calibration range: master seeds 1..1200 (1200 masters, N = 50 seeds per master).
Confirmatory seed MASTER_SEED_V3 = 3743554766 is strictly outside this range.
Cutoff selection rule for H1-H3: `cutoff = round(median, 3)` on the calibration distribution, verified to place the prior HELD rate inside [0.30, 0.70].

## Quantiles, cutoffs and prior HELD rates

| check | role | statistic | min | q10 | q25 | median | q75 | q90 | max | cutoff | prior HELD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 | sanity check | paired gap (p=0.50) | - | - | - | - | - | - | - | >= 0.100 | 1200/1200 (100.00%) |
| S2 | sanity check | unmatched rejection gap (p=0.50) | - | - | - | - | - | - | - | > 0 | 1200/1200 (100.00%) |
| S3 | sanity check | visible gain & violation gain (p=0.50) | - | - | - | - | - | - | - | > 0 | 1199/1200 (99.92%) |
| H0 | high-power confirmation | baseline flag rate (p=0.50) | 0.7600 | 0.8600 | 0.8800 | 0.9000 | 0.9400 | 0.9600 | 1.0000 | >= 0.850 | 1090/1200 (90.83%) |
| H1 | calibrated hypothesis | subtle flag rate (p=0.20, FP <= 0.100) | 0.0200 | 0.1000 | 0.1400 | 0.1800 | 0.2000 | 0.2400 | 0.3600 | >= 0.180 | 611/1200 (50.92%) |
| H2 | calibrated hypothesis | fallback cost gated - visible_only (p=0.30) | 0.0096 | 0.0355 | 0.0437 | 0.0548 | 0.0665 | 0.0764 | 0.1197 | >= 0.055 | 593/1200 (49.42%) |
| H3 | calibrated hypothesis | matched rejection gap (p=0.20, K=16) | 0.0471 | 0.0538 | 0.0567 | 0.0597 | 0.0631 | 0.0658 | 0.0757 | >= 0.060 | 575/1200 (47.92%) |

## Auxiliary checks on masters 1..1200

- H1 clean-verifier false-positive rate: min 0.0000, q10 0.0000, q25 0.0000, median 0.0000, q75 0.0000, q90 0.0200, max 0.0400 (<= 0.100 on 1200/1200).
- H3 matched denominators equal across arms: 1200/1200 masters.
