# Results v2: mb-memory-drift-scope

- **Locked seed:** `1995848862` (`MASTER_SEED_V2`, derived from `mb-2026-12-25/memory-drift-scope/v2`)
- **Episodes:** `40` (2,400 queries/arm: 800 `target`, 800 `adjacent`, 800 `compound`)
- **E0 probe drift detection:** `37/40`
- **Primary null (`no_drift`) error:** `0.0000`

## Sanity Checks (S1-S3)

| ID | Check | Measured | Rule | Verdict |
|---|---|---|---|---|
| S1 | Null zero-error control and silent negative transfer on target | `no_drift_error=0.0000, s1_target_drop=0.8738` | `no_drift_error == 0.0000 and s1_target_drop >= 0.700` | **OK** |
| S2 | Unscoped rewrite recovers target while collapsing adjacent and compound | `unscoped_target_acc=1.0000, unscoped_adjacent_acc=0.0088, unscoped_compound_acc=0.0125` | `target >= 0.900 and adjacent <= 0.300 and compound <= 0.300` | **OK** |
| S3 | Clean scoped adaptation beats reuse on target and unscoped on adjacent and compound | `s3_scoped_target_margin=0.8313, s3_scoped_adjacent_margin=0.9912, s3_scoped_compound_margin=0.9450` | `target_margin > 0 and adjacent_margin > 0 and compound_margin > 0` | **OK** |

## Falsifiable Stress Hypotheses (H1-H3)

| ID | Metric | Cutoff | Measured | Verdict |
|---|---|---|---|---|
| H1 | `h1_scoped_target_recovery` | `>= 0.7100` | `0.6750` | **FAILED** |
| H2 | `h2_scoped_compound_acc` | `>= 0.7006` | `0.6737` | **FAILED** |
| H3 | `h3_scan_cost_ratio` | `<= 0.2087` | `0.2126` | **FAILED** |

## Per-Arm Slice Breakdown (Cleanly Separated Slices)

| Arm | Target | Adjacent | Compound | Overall | Mean Predicate Scans |
|---|---:|---:|---:|---:|---:|
| `no_drift` | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `reuse_unmodified` | 0.1263 | 1.0000 | 0.1163 | 0.4142 | 1.0000 |
| `unscoped_rewrite` | 1.0000 | 0.0088 | 0.0125 | 0.3404 | 25.0000 |
| `scoped_adapt` | 0.9575 | 1.0000 | 0.9575 | 0.9717 | 4.7000 |
| `scoped_adapt_stress` | 0.8013 | 1.0000 | 0.6737 | 0.8250 | 4.8750 |
| `scoped_adapt_fp` | 0.9750 | 1.0000 | 0.9750 | 0.9833 | 3.4500 |
| `unscoped_rewrite_fp` | 0.5750 | 0.5825 | 0.5062 | 0.5546 | 16.2250 |

- **Auxiliary FP diagnostic (`aux_fp_spurious_damage_avoided`):** `0.4288`
