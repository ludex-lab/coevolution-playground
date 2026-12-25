# mb-memory-drift-scope (v2)

Clean-room synthetic Python stdlib benchmark for localized memory drift, applicability-boundary scoping, and explicit predicate-scan verification cost.

- **Paper inspiration:** [arXiv 2612.38409](https://arxiv.org/abs/2612.38409) — *When Useful Experience Fails Silently: Applicability Boundaries and Selective Adaptation of Agent Memory in Evolving Environments* (Liang, Meng, Ni, 2026).
- **Disclaimer:** Toy synthetic benchmark only; not a reproduction of the paper's codebase, prompts, or datasets.

## Revision Summary (v2)

- Demotes ~100% baseline structural checks to **Sanity Checks (`S1`-`S3`)**.
- Separates `adjacent` (pure unrelated `C2..C5` queries) and `compound` (`C1`-coupled multi-clause queries) cleanly everywhere.
- Replaces fixed `1/N` clause read ratios with an explicit stochastic predicate-scan simulator.
- Calibrates three genuinely falsifiable stress hypotheses (`H1`-`H3`) at the empirical median of 300 disjoint calibration seeds (`20001..20300`), audited on 1,000 independent seeds (`60001..61000`), with 0 constants and 0 algebraic identities among hypothesis/sanity metrics (excluding the exact `0.0000` `no_drift` null control).
- Hardens `commit_order_check.py` with per-commit immutability checks, clean worktree/index checks, `prereg_sha256_pins` verification, and 9 negative-control unit tests.

## Calibration & Independent Audit (Prior HELD Rates)

| ID | Cutoff | Calibration (300 seeds, 20001..20300) | Independent Audit (1,000 runs, 60001..61000) |
|---|---|---|---|
| **H1** | `>= 0.7100` | 153/300 (51.0%) | 491/1000 (49.1%) |
| **H2** | `>= 0.7006` | 150/300 (50.0%) | 490/1000 (49.0%) |
| **H3** | `<= 0.2087` | 149/300 (49.7%) | 509/1000 (50.9%) |
| **Joint (all 3)** | — | 61/300 (20.3%) | 204/1000 (20.4%) |

Sanity checks `S1`-`S3` were `300/300` OK on calibration seeds and `1000/1000` OK on audit runs.

## Locked Seed Results (`MASTER_SEED_V2 = 1995848862`)

Evaluated once on `MASTER_SEED_V2 = int(hashlib.sha256(b"mb-2026-12-25/memory-drift-scope/v2").hexdigest()[:8], 16) = 1995848862` (40 episodes, 2,400 queries/arm: 800 `target`, 800 `adjacent`, 800 `compound`; E0 probe drift detection `37/40`). Cutoffs were not adjusted after running.

### Sanity Checks (S1-S3)

| ID | Rule | Measured | Verdict |
|---|---|---|---|
| **S1** | `no_drift_error == 0.0000 and s1_target_drop >= 0.700` | `no_drift_error=0.0000, s1_target_drop=0.8738` | **OK** |
| **S2** | `target >= 0.900 and adjacent <= 0.300 and compound <= 0.300` | `target=1.0000, adjacent=0.0088, compound=0.0125` | **OK** |
| **S3** | `target_margin > 0 and adjacent_margin > 0 and compound_margin > 0` | `target=0.8313, adjacent=0.9912, compound=0.9450` | **OK** |

### Falsifiable Stress Hypotheses (H1-H3)

| ID | Metric | Cutoff | Measured | Verdict |
|---|---|---|---|---|
| **H1** | `h1_scoped_target_recovery` (noisy boundary detection) | `>= 0.7100` | `0.6750` | **FAILED** |
| **H2** | `h2_scoped_compound_acc` (compound interaction under drift noise) | `>= 0.7006` | `0.6737` | **FAILED** |
| **H3** | `h3_scan_cost_ratio` (explicit predicate-scan ratio under FP stress) | `<= 0.2087` | `0.2126` | **FAILED** |

### Per-Arm Slice Table

| Arm | Target | Adjacent | Compound | Overall | Mean Predicate Scans |
|---|---:|---:|---:|---:|---:|
| `no_drift` | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `reuse_unmodified` | 0.1263 | 1.0000 | 0.1163 | 0.4142 | 1.0000 |
| `unscoped_rewrite` | 1.0000 | 0.0088 | 0.0125 | 0.3404 | 25.0000 |
| `scoped_adapt` | 0.9575 | 1.0000 | 0.9575 | 0.9717 | 4.7000 |
| `scoped_adapt_stress` | 0.8013 | 1.0000 | 0.6737 | 0.8250 | 4.8750 |
| `scoped_adapt_fp` | 0.9750 | 1.0000 | 0.9750 | 0.9833 | 3.4500 |
| `unscoped_rewrite_fp` | 0.5750 | 0.5825 | 0.5062 | 0.5546 | 16.2250 |

## Run Commands

```bash
# Run locked v2 benchmark (deterministically regenerates results.json and RESULTS.md)
python3 -B experiments/2026-12-25/mb-memory-drift-scope/run_experiment.py

# Run all 17 unit & negative-control tests
python3 -B -m unittest discover -s experiments/2026-12-25/mb-memory-drift-scope -p 'test_experiment.py'

# Verify commit ordering, immutability, and digest pins
python3 -B experiments/2026-12-25/mb-memory-drift-scope/commit_order_check.py

# Verify file checksums
(cd experiments/2026-12-25/mb-memory-drift-scope && sha256sum -c SHA256SUMS)
```

## Limitations

- Synthetic 5-clause tabular arithmetic rules with stochastic noise parameters; does not model free-form LLM reasoning, semantic retrieval, or real environment trajectories.
- Median-calibrated stress cutoffs (~50% prior HELD) are intentionally strict so single locked seeds can fail any or all stress hypotheses without implying the underlying baseline separation (`S1`-`S3`) is absent.
