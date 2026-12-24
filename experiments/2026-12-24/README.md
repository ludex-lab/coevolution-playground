# experiments/2026-12-24

| experiment folder | paper | one-line result |
|---|---|---|
| [mb-verifier-signal-spec-drift](mb-verifier-signal-spec-drift/) | [arXiv 2612.36177](https://arxiv.org/abs/2612.36177) | Stdlib toy, clean-room: synthetic self-rewriting rule sets over 4 generations and 50 seeds. v1 (MASTER_SEED 2236038297): H1-H4 HELD. v2 (MASTER_SEED_V2 1418821894): S1-S3 HELD, H0-H3 FAILED. v3 calibrated on masters 1..1200 (MASTER_SEED_V3 3743554766): sanity checks S1-S3 HELD; high-power confirmation H0 HELD (flag 0.9200); calibrated hypotheses H1 HELD (subtle flag 0.1800 >= 0.180, clean FP 0.0000), H2 FAILED (fallback cost 0.0313 < 0.055 at p=0.30), H3 HELD (matched gap 0.0601 >= 0.060, denominators 3210 = 3210). Toy only, not a paper reproduction. |

Do not merge experiment PRs without Ork review.
