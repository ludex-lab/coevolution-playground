# experiments/2026-12-27

| experiment folder | paper | one-line result |
|---|---|---|
| [mb-forget-stale-history](mb-forget-stale-history/) | [arXiv 2612.41181](https://arxiv.org/abs/2612.41181) | Stdlib toy, clean-room exact-Fraction 4-policy (`always_keep`, `always_clear`, `selective`, `shuffled`) benchmark across `slip` (120) + `hold` (120) episodes, calibrated on 300 seeds (`20001..20300`) with 500-seed audit (`60001..60500`). Locked `MASTER_SEED = 739448973`: `S1`–`S4` HELD; `H1` FAILED (`gap=1/15 > 1/30`), `H2` FAILED (`min_margin=37/240 < 41/240`), `H3` HELD (`adv_diff=7/120 >= 1/120`). Toy only, not a paper reproduction. |

Do not merge experiment PRs without Ork review.
