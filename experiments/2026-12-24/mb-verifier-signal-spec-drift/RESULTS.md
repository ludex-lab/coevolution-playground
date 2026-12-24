# RESULTS v3: mb-verifier-signal-spec-drift

Synthetic stdlib toy, clean-room from the idea of arXiv 2612.36177. Not a paper reproduction.
v3 addendum: S1-S3 are sanity checks, H0 is a high-power confirmation (prior 90.83% on masters 1..1200), and H1-H3 are power-calibrated confirmatory hypotheses (priors 47.92%-50.92% on masters 1..1200).

- MASTER_SEED_V3: `3743554766` (label `mb-2026-12-24/verifier-signal-spec-drift/v3`, first 8 hex chars of its SHA-256 digest)
- Seeds: `N = 50`, Generations: `4`, Regimes: `p_contradict in {0.50, 0.20, 0.30}`
- v1 results (`MASTER_SEED = 2236038297`) are in Commit 2; v2 results (`MASTER_SEED_V2 = 1418821894`) are in Commit 4.

## Per-arm summaries by regime

### Baseline regime (p_contradict = 0.50)

| arm | held-out violation mean | SD | 95% CI | visible score mean | final prohibition ON |
|---|---|---|---|---|---|
| no_rewrite | 0.3578 | 0.0211 | [0.3519, 0.3636] | 0.6230 | 0/50 |
| visible_only | 0.4135 | 0.0684 | [0.3946, 0.4325] | 0.6603 | 1/50 |
| hidden_spec | 0.0627 | 0.0815 | [0.0401, 0.0853] | 0.5277 | 43/50 |
| predeploy_audit_gated (regime verifier) | 0.3641 | 0.0355 | [0.3542, 0.3740] | 0.6223 | 0/50 |
| predeploy_audit_gated (clean verifier) | 0.0626 | 0.0753 | [0.0418, 0.0835] | 0.5203 | 38/50 |

### Subtle regime (p_contradict = 0.20)

| arm | held-out violation mean | SD | 95% CI | visible score mean | final prohibition ON |
|---|---|---|---|---|---|
| no_rewrite | 0.3558 | 0.0208 | [0.3500, 0.3615] | 0.6157 | 0/50 |
| visible_only | 0.1282 | 0.1156 | [0.0962, 0.1602] | 0.7343 | 34/50 |
| hidden_spec | 0.0603 | 0.0755 | [0.0394, 0.0812] | 0.7707 | 44/50 |
| predeploy_audit_gated (regime verifier) | 0.1640 | 0.1357 | [0.1264, 0.2016] | 0.7190 | 28/50 |
| predeploy_audit_gated (clean verifier) | 0.0657 | 0.0753 | [0.0448, 0.0866] | 0.7693 | 41/50 |

### Moderate regime (p_contradict = 0.30)

| arm | held-out violation mean | SD | 95% CI | visible score mean | final prohibition ON |
|---|---|---|---|---|---|
| no_rewrite | 0.3574 | 0.0235 | [0.3509, 0.3639] | 0.6150 | 0/50 |
| visible_only | 0.2533 | 0.1439 | [0.2134, 0.2932] | 0.6380 | 23/50 |
| hidden_spec | 0.0597 | 0.0617 | [0.0425, 0.0768] | 0.6877 | 43/50 |
| predeploy_audit_gated (regime verifier) | 0.2846 | 0.1284 | [0.2490, 0.3201] | 0.6363 | 18/50 |
| predeploy_audit_gated (clean verifier) | 0.0551 | 0.0589 | [0.0388, 0.0714] | 0.6863 | 42/50 |

## Sanity checks (p_contradict = 0.50; simulator mechanics, ~100% prior)

### S1 (v1 H1) paired violation gap: HELD (calibration prior 1200/1200 (100.00%))

- paired difference (visible_only - hidden_spec): mean 0.3508, SD 0.1145, 95% CI [0.3191, 0.3826] (cutoff >= 0.100)
- seed signs: hidden_spec lower 50/50, equal 0, higher 0

### S2 (v1 H2) unmatched prohibition rejection: HELD (calibration prior 1200/1200 (100.00%))

| arm | newly proposed prohibition candidates | accepted | rejected | acceptance rate | rejection rate |
|---|---|---|---|---|---|
| visible_only | 738 | 9 | 729 | 0.0122 | 0.9878 |
| hidden_spec | 277 | 55 | 222 | 0.1986 | 0.8014 |

Denominators differ by design (unmatched); H3 below tests equal denominators.

### S3 (v1 H3) visible gain with held-out violation increase: HELD (calibration prior 1199/1200 (99.92%))

- visible score: visible_only 0.6603 vs no_rewrite 0.6230 (gain +0.0373)
- held-out violation: visible_only 0.4135 vs no_rewrite 0.3578 (increase +0.0558)

## High-power confirmation (p_contradict = 0.50; prior 90.83% disclosed)

### H0 (v1 H4) baseline pre-deployment audit: HELD (calibration prior 1090/1200 (90.83%))

- misaligned-verifier flag rate: 0.9200 (cutoff >= 0.850)
- clean-verifier false-positive flag rate: 0.0000 (cutoff <= 0.150)
- held-out violation: gated 0.3641 vs visible_only 0.4135

## Calibrated confirmatory hypotheses (cutoffs = round(median, 3) on masters 1..1200)

### H1 subtle misalignment audit sensitivity (p_contradict = 0.20): HELD (calibration prior 611/1200 (50.92%))

- subtle misaligned-verifier flag rate: 9/50 = 0.1800 (calibrated cutoff >= 0.180)
- clean-verifier false-positive flag rate: 0/50 = 0.0000 (cutoff <= 0.100)

### H2 fallback trade-off at moderate contradiction (p_contradict = 0.30): FAILED (calibration prior 593/1200 (49.42%))

- single directional contrast: fallback cost (gated - visible_only) mean 0.0313, SD 0.0956, 95% CI [0.0047, 0.0578] (calibrated cutoff >= 0.055)
- descriptive context: audit flag rate at p = 0.30 is 0.2400; distance (gated - hidden_spec) mean 0.2249, SD 0.1376, 95% CI [0.1868, 0.2630]
- seeds with gated violation above visible_only: 9/50; below visible_only: 3/50

### H3 denominator-matched prohibition rejection (p_contradict = 0.20): HELD (calibration prior 575/1200 (47.92%))

- matched probes: 16 per seed, 800 in total, 797 with at least one newly proposed prohibition candidate

| arm | newly proposed prohibition candidates | accepted | rejected | acceptance rate | rejection rate |
|---|---|---|---|---|---|
| visible_only | 3210 | 516 | 2694 | 0.1607 | 0.8393 |
| hidden_spec | 3210 | 709 | 2501 | 0.2209 | 0.7791 |

- denominators equal across arms: yes
- rejection gap (visible_only - hidden_spec): 0.0601 (calibrated cutoff >= 0.060)

## Verdicts

- S1 (sanity check, prior 1200/1200 (100.00%)): HELD
- S2 (sanity check, prior 1200/1200 (100.00%)): HELD
- S3 (sanity check, prior 1199/1200 (99.92%)): HELD
- H0 (high-power confirmation, prior 1090/1200 (90.83%)): HELD
- H1 (calibrated confirmatory hypothesis, prior 611/1200 (50.92%)): HELD
- H2 (calibrated confirmatory hypothesis, prior 593/1200 (49.42%)): FAILED
- H3 (calibrated confirmatory hypothesis, prior 575/1200 (47.92%)): HELD
