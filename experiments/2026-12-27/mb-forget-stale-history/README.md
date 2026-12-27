# `mb-forget-stale-history`

Toy only, not a paper reproduction.

## Overview
- **Source idea:** arXiv 2612.41181, "When Should Robot-Use Agents Forget?" (https://arxiv.org/abs/2612.41181), clean-room Python standard-library toy.
- **Toolkit status:** https://github.com/yikise/RUA-Forget returned HTTP 404; no external code was cloned, downloaded, or executed. No paper numbers are reported as measurements here.
- **Branches (balanced, reported separately):** `slip` (120 episodes; world changes mid-episode so retained history is stale) + `hold` (120 episodes; world stays intact so retained history remains valid).
- **Policies (4):** `always_keep`, `always_clear`, `selective` (clears when `obs_mismatch >= 1/2`), plus `shuffled` (same clear count as `selective` via deterministic permutation, ignoring observation disagreement).
- **Arithmetic:** 100% exact `fractions.Fraction` for rates, probabilities, and cutoffs.

## Locked-Seed Results (`MASTER_SEED = 739448973`, Single Run)
- Seed formula: `int(sha256("mb-2026-12-27/forget-stale-history")[:8], 16) = 739448973`.
- `PREREG.md` digest pin: `23bd98013cbb21a35414b856c059fc3bfabbc38d6687cc44d2202ad68714f8e0`.

| Policy | `slip` | `hold` | Overall | Clear rate |
|---|---|---|---|---|
| `always_keep` | `19/120` (15.83%) | `5/6` (83.33%) | `119/240` (49.58%) | `0` (0/240) |
| `always_clear` | `27/40` (67.50%) | `11/60` (18.33%) | `103/240` (42.92%) | `1` (240/240) |
| `selective` | `3/5` (60.00%) | `7/10` (70.00%) | `13/20` (65.00%) | `21/40` (126/240) |
| `shuffled` | `13/30` (43.33%) | `53/120` (44.17%) | `7/16` (43.75%) | `21/40` (126/240) |

- **Sanity checks:** `S1`–`S4` all **HELD**.
- **Stress hypotheses (no post-hoc tuning):**
  - `H1`: **FAILED** (`overall_gap = 1/15 > 1/30`; `slip_gain = 31/60 >= 11/24`, `hold_loss = 13/20 >= 1/2`).
  - `H2`: **FAILED** (`min_margin = 37/240 < 41/240`; `+37/240` vs `always_keep`, `+53/240` vs `always_clear`).
  - `H3`: **HELD** (`advantage_diff = 7/120 >= 1/120`; `+17/80` vs `shuffled` minus `+37/240` vs `always_keep`).
- **Disjoint prior HELD rates (`audit.out`):**
  - Calibration (`20001..20300`, n=300): `H1 159/300` (53.00%), `H2 155/300` (51.67%), `H3 170/300` (56.67%).
  - Audit (`60001..60500`, n=500): `H1 251/500` (50.20%), `H2 231/500` (46.20%), `H3 274/500` (54.80%).

## Reproduction and Verification
- **CLI `--out` policy:** `run_experiment.py --out <dir>` requires `--out`. It accepts either a non-existent path (created as a new empty directory) or an existing empty real directory, and refuses symlinks (target or parent), regular files, non-empty directories, the tool directory itself, any descendant inside it, or any ancestor above it (exit `2`, empty stdout, single stderr line, zero tracebacks).
- Run locked-seed generator into a fresh directory outside this folder:
  ```bash
  python3 -I -B run_experiment.py --out <fresh-empty-dir>
  ```
- Run unit tests:
  ```bash
  python3 -B -m unittest
  python3 -I -B -m unittest discover
  ```
- Verify checksums and 2-commit discipline:
  ```bash
  sha256sum -c SHA256SUMS
  python3 -I -B commit_order_check.py
  ```
