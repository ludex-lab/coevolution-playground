# experiments/2026-12-25

| experiment folder | paper | one-line result |
|---|---|---|
| [mb-memory-drift-scope](mb-memory-drift-scope/) | [arXiv 2612.38409](https://arxiv.org/abs/2612.38409) | Stdlib toy v2, clean-room: synthetic 5-clause rule table (v1 -> v2 single-clause drift) over 40 episodes (2,400 queries/arm; separated target/adjacent/compound slices), calibrated on 300 seeds (20001..20300) and audited on 1,000 runs (60001..61000) near 50% prior HELD each (joint 20.4%). Locked MASTER_SEED_V2 1995848862: S1-S3 OK (no_drift error 0.0000, target drop 0.8738); H1 FAILED (0.6750 vs >= 0.7100); H2 FAILED (0.6737 vs >= 0.7006); H3 FAILED (0.2126 vs <= 0.2087); 17/17 tests including 9/9 tamper controls. Toy only, not a paper reproduction. |

Do not merge experiment PRs without Ork review.
