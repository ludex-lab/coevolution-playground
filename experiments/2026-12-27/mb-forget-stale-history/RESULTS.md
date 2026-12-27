# Results: `mb-forget-stale-history`

Toy only, not a paper reproduction. Idea from arXiv 2612.41181 (https://arxiv.org/abs/2612.41181).

- Locked seed string: `mb-2026-12-27/forget-stale-history`
- Locked `MASTER_SEED`: `739448973`
- Episodes: `120` `slip` + `120` `hold` = `240` total; `TAU = 1/2`
- `PREREG.md` digest pin: `23bd98013cbb21a35414b856c059fc3bfabbc38d6687cc44d2202ad68714f8e0`

## Per-Branch and Overall Metrics (Exact Fractions)

| Policy | `slip` success | `hold` success | Overall success | Clear count | Clear rate | `slip` clear rate | `hold` clear rate |
|---|---|---|---|---|---|---|---|
| `always_keep` | `19/120` (15.83%) | `5/6` (83.33%) | `119/240` (49.58%) | `0/240` | `0` (0.00%) | `0` (0.00%) | `0` (0.00%) |
| `always_clear` | `27/40` (67.50%) | `11/60` (18.33%) | `103/240` (42.92%) | `240/240` | `1` (100.00%) | `1` (100.00%) | `1` (100.00%) |
| `selective` | `3/5` (60.00%) | `7/10` (70.00%) | `13/20` (65.00%) | `126/240` | `21/40` (52.50%) | `7/8` (87.50%) | `7/40` (17.50%) |
| `shuffled` | `13/30` (43.33%) | `53/120` (44.17%) | `7/16` (43.75%) | `126/240` | `21/40` (52.50%) | `61/120` (50.83%) | `13/24` (54.17%) |

## Sanity Checks

| Check | Name | Verdict |
|---|---|---|
| `S1` | `deterministic_replay` | **HELD** |
| `S2` | `static_policies_ignore_tau` | **HELD** |
| `S3` | `shuffled_matches_selective_clear_count` | **HELD** |
| `S4` | `static_clear_count_limits` | **HELD** |

## Stress Hypotheses (Locked Seed, Single Run)

| Hypothesis | Measured | Locked Cutoff | Verdict |
|---|---|---|---|
| `H1` | gap=`1/15`, slip_gain=`31/60`, hold_loss=`13/20` | gap<=`1/30`, slip>=`11/24`, hold>=`1/2` | **FAILED** |
| `H2` | min_margin=`37/240` (vs always_keep=`37/240`, vs clear=`53/240`) | >=`41/240` | **FAILED** |
| `H3` | adv_diff=`7/120` (vs shuf=`17/80`, vs always_keep=`37/240`) | >=`1/120` | **HELD** |

## Calibration and Disjoint Audit Prior HELD Rates

- Calibration (`20001..20300`, n=300): H1=`159/300` (53.00%), H2=`155/300` (51.67%), H3=`170/300` (56.67%).
- Audit (`60001..60500`, n=500): H1=`251/500` (50.20%), H2=`231/500` (46.20%), H3=`274/500` (54.80%).
