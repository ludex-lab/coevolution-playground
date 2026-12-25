# Preregistration v2: Localized Memory Drift & Scoped Adaptation

- **Paper inspiration:** arXiv `2612.38409` — *When Useful Experience Fails Silently: Applicability Boundaries and Selective Adaptation of Agent Memory in Evolving Environments* (https://arxiv.org/abs/2612.38409)
- **Scope:** Clean-room synthetic Python stdlib benchmark (toy only; not a reproduction of the paper's codebase or datasets).
- **Revision note (v2):** Demotes ~100% baseline structural checks to Sanity Checks (`S1`-`S3`), separates `adjacent` (pure unrelated C2..C5) and `compound` (C1-coupled multi-clause) slices cleanly, replaces fixed `1/N` read ratios with an explicit stochastic predicate-scan simulator, eliminates all algebraic identities and fixed constants among hypothesis metrics, and calibrates three falsifiable stress hypotheses (`H1`-`H3`) near ~50% prior HELD on disjoint calibration seeds.

## Locked Seed & Disjoint Splits

- **Calibration seeds (300, cutoff estimation only):** `20001..20300`
- **Independent audit seeds (1,000, prior HELD check only):** `60001..61000`
- **Locked evaluation seed (run once after commit):**
  `MASTER_SEED_V2 = int(hashlib.sha256(b"mb-2026-12-25/memory-drift-scope/v2").hexdigest()[:8], 16) = 1995848862`
- **Episodes per seed:** `40` episodes x `60` queries/episode (`20 target`, `20 adjacent`, `20 compound`) = `2,400` queries/arm.
- **No post-hoc cutoff adjustment:** Cutoffs below are locked before running `MASTER_SEED_V2`. Any hypothesis below/above its cutoff on the locked seed is recorded honestly as `FAILED`.

## Slice Definitions (Clean Separation)

- `target`: Single-clause queries exercising drifted clause `C1`.
- `adjacent`: Pure unrelated single-clause queries exercising unchanged clauses `C2..C5` only.
- `compound`: Multi-clause queries coupling drifted `C1` with an unchanged clause from `C2..C5`.

## Sanity Checks (Baseline Structural Gates, S1-S3)

These verify the synthetic task mechanics (~100% expected; not counted as falsifiable hypotheses):

- **S1:** `no_drift` primary control has `0.0000` error across `target`, `adjacent`, and `compound`, AND `no_drift.target_acc - reuse_unmodified.target_acc >= 0.700`.
- **S2:** `unscoped_rewrite` recovers `target_acc >= 0.900` while collapsing `adjacent_acc <= 0.300` and `compound_acc <= 0.300`.
- **S3:** Clean `scoped_adapt` beats `reuse_unmodified` on `target_acc` AND beats `unscoped_rewrite` on both `adjacent_acc` and `compound_acc`.

## Falsifiable Stress Hypotheses (H1-H3, Median-Calibrated)

| ID | Stress Regime & Metric | Cutoff | Calibration (300 seeds, 20001..20300) | Independent Audit (1,000 runs, 60001..61000) |
|---|---|---|---|---|
| **H1** | Noisy boundary detection (`h1_scoped_target_recovery = scoped_adapt_stress.target_acc - reuse_unmodified.target_acc`) | `>= 0.7100` | 153/300 (51.0%) | 491/1000 (49.1%) |
| **H2** | Compound multi-clause interaction preservation under drift noise (`h2_scoped_compound_acc = scoped_adapt_stress.compound_acc`) | `>= 0.7006` | 150/300 (50.0%) | 490/1000 (49.0%) |
| **H3** | Explicit predicate-scan verification cost ratio under false-positive stress (`h3_scan_cost_ratio = scoped_adapt_fp.mean_predicate_scans / unscoped_rewrite_fp.mean_predicate_scans`) | `<= 0.2087` | 149/300 (49.7%) | 509/1000 (50.9%) |

- **Joint all-3 prior HELD:** Calibration `61/300 (20.3%)`, Independent Audit `204/1000 (20.4%)`.
- **Sanity S1-S3 prior OK:** Calibration `300/300` each, Independent Audit `1000/1000` each.
- **Identity & constant audit (1,300 seeds):** 0 constants among hypothesis/sanity metrics (excluding exact `no_drift_error = 0.0`) and 0 pairwise sum/difference identities.
