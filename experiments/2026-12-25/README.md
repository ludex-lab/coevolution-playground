# experiments/2026-12-25

| experiment folder | paper | one-line result |
|---|---|---|
| [mb-memory-drift-scope](mb-memory-drift-scope/) | [arXiv 2612.38409](https://arxiv.org/abs/2612.38409) | Stdlib toy v2, clean-room: synthetic 5-clause rule table (v1 -> v2 single-clause drift) over 40 episodes (2,400 queries/arm; separated target/adjacent/compound slices), calibrated on 300 seeds (20001..20300) and audited on 1,000 runs (60001..61000) near 50% prior HELD each (joint 20.4%). Locked MASTER_SEED_V2 1995848862: S1-S3 OK (no_drift error 0.0000, target drop 0.8738); H1 FAILED (0.6750 vs >= 0.7100); H2 FAILED (0.6737 vs >= 0.7006); H3 FAILED (0.2126 vs <= 0.2087); 17/17 tests including 9/9 tamper controls. Toy only, not a paper reproduction. |
| [w64-reward-timing-bank-vs-interrupt](w64-reward-timing-bank-vs-interrupt/) | [Gcores dev log 223934, Last Barricade](https://www.gcores.com/articles/223934) (idea only) | Stdlib toy, clean-room: synthetic discrete-tick wave auto-battler banking level-up cards at wave end vs mid-wave interrupts (`pause_now`, `bank_only`, `bank_manual`, `random_open` timing-blind null). MASTER_SEED 2647255954 (300 runs): S1-S3 HELD; H1 HELD (43/150 >= 4/15); H2 FAILED (8/75 < 11/100, miss 1/300); H3 HELD (86/1257 >= 127/2000). Demo run 0: `pause_now` 38 mid-wave interrupts, `bank_only` 0, `bank_manual` 9. Toy only, not a paper reproduction. |

Do not merge experiment PRs without Ork review.
