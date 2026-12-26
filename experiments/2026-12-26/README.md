# experiments/2026-12-26

| experiment folder | paper | one-line result |
|---|---|---|
| [mb-recheck-pressure-switch](mb-recheck-pressure-switch/) | [arXiv 2612.40612](https://arxiv.org/abs/2612.40612) | Stdlib toy, clean-room: 4-arm multi-turn sycophancy vs scratch recheck across low-noise (160 eps) and stress (180 eps) regimes, calibrated on 300 seeds (20001..20300) and audited on 1,000 seeds (60001..61000). Locked MASTER_SEED 1138267124: S1-S3 HELD; H1 HELD (unjust switch reduction 0.4818 >= 0.4476), H2 FAILED (justified correction 0.7571 < 0.8333), H3 FAILED (net acc gain 0.1222 < 0.1889). Toy only, not a paper reproduction. |
| [w65-village-homeostasis-shift-retro](w65-village-homeostasis-shift-retro/) | [Ludex Village](https://ludex-lab.github.io/) (synthetic) | Stdlib toy, clean-room exact-Fraction retrospective monitor (`cusum` vs `cum_avg`, 300 streams/arm across Naru, Yeoul, Batang in fixed order, 40 days, 4 checks/day; live village telemetry `UNVERIFIED`). Audited on 400 seeds (30001..30400): working P(HELD) 49.50%-55.25%, stationary_null 0/400. Locked MASTER_SEED 1328843133: S1-S3 HELD; H1 HELD (143/150 >= 19/20), H2 FAILED (4/15 < 43/150), H3 FAILED (39/100 < 119/300). Near-zero stationary_null false alarms apply only to `cusum` (~2.5%), not `cum_avg` (~14.1%). |

Do not merge experiment PRs without Ork review.
