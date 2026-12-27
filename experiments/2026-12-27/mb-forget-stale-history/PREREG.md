# Preregistration: `mb-forget-stale-history`

Toy only, not a paper reproduction.

## Source Idea
- Paper: arXiv 2612.41181, "When Should Robot-Use Agents Forget?" (https://arxiv.org/abs/2612.41181), idea only.
- Linked toolkit URL https://github.com/yikise/RUA-Forget returned HTTP 404; no external code was cloned, fetched, or executed.
- Clean-room Python standard-library synthetic benchmark. Paper figures are not treated as measurements here.

## Question
Clearing dialogue history can help after the world changes (`slip`) and hurt when the world stays unchanged (`hold`). Does a `selective` clear triggered only when a noisy observation disagrees with retained history beyond a fixed threshold beat both `always_keep` and `always_clear` on balanced overall success, and beat a `shuffled` trigger that clears at the exact same rate while ignoring the observation?

## Branches and Policies
- **Branches (balanced mix, reported separately):**
  - `slip`: 120 episodes per seed; world state changes mid-episode so retained history is stale.
  - `hold`: 120 episodes per seed; world state stays intact so retained history remains valid (control for clearing harm).
  - Total: 240 episodes per seed.
- **Policies (4):**
  - `always_keep`: never clears retained history (0 clears).
  - `always_clear`: always clears retained history (240 clears).
  - `selective`: clears if and only if `obs_mismatch >= TAU`, where `TAU = 1/2`.
  - `shuffled`: clears the exact same episode count as `selective` via a deterministic seeded permutation (`seed ^ 0x5A5A5A5A`), ignoring observation disagreement (control for observation use).

## Exact-Fraction World Model
All rates, probabilities, and thresholds use `fractions.Fraction`:
- Observation disagreement `obs_mismatch` is drawn on a 1/100 grid from four discrete uniform draws in `0..25`, shifted by `-16/100` on `hold` (clamped to `[0, 1]`) and `+16/100` on `slip` (clamped to `[0, 1]`), yielding overlapping noisy observations around `TAU = 1/2`.
- Outcome success probabilities (evaluated with a shared per-episode uniform draw `u in 0..99`):
  - `slip` retain: `20/100` (`1/5`); `slip` clear: `70/100` (`7/10`).
  - `hold` retain: `83/100`; `hold` clear: `28/100`.

## Seed Derivation and Disjoint Splits
- **Calibration seeds (cutoff selection):** `20001..20300` (300 seeds).
- **Audit seeds (prior HELD rate check, disjoint):** `60001..60500` (500 seeds).
- **Locked evaluation seed (single run, frozen before execution):**
  - Fixed string: `"mb-2026-12-27/forget-stale-history"`
  - Formula: `MASTER_SEED = int(hashlib.sha256(b"mb-2026-12-27/forget-stale-history").hexdigest()[:8], 16) = 739448973`.
- No post-hoc cutoff edits. Any stress hypothesis that misses its cutoff on `MASTER_SEED` is recorded as `FAILED`.

## Sanity Checks (Structural Invariants)
- `S1`: Deterministic replay from the same seed yields identical metrics across all four policies.
- `S2`: `always_keep` and `always_clear` ignore `TAU` (identical outcomes at `TAU = 1/10` vs `TAU = 9/10`).
- `S3`: `shuffled` clear count equals `selective` clear count on the exact same episodes.
- `S4`: `always_keep` clear count is `0/240` and `always_clear` clear count is `240/240`.

## Preregistered Stress Hypotheses (Locked Cutoffs)
Cutoffs calibrated on `20001..20300` (300 seeds) and audited on `60001..60500` (500 seeds) so prior HELD rates sit near 50%:
- **H1 (Masked Branch Split):** On the balanced mix, `|overall(always_clear) - overall(always_keep)| <= 1/30`, while `slip(always_clear) - slip(always_keep) >= 11/24` and `hold(always_keep) - hold(always_clear) >= 1/2`.
  - Calibration prior HELD: `159/300` (`53/100`, 53.00%); Audit prior HELD: `251/500` (50.20%).
- **H2 (Selective Beats Both Static Policies):** `min(overall(selective) - overall(always_keep), overall(selective) - overall(always_clear)) >= 41/240`.
  - Calibration prior HELD: `155/300` (`31/60`, 51.67%); Audit prior HELD: `231/500` (46.20%).
- **H3 (Selective Advantage Over Shuffled Exceeds Advantage Over `always_keep`):** `(overall(selective) - overall(shuffled)) - (overall(selective) - overall(always_keep)) >= 1/120`.
  - Calibration prior HELD: `170/300` (`17/30`, 56.67%); Audit prior HELD: `274/500` (54.80%).

## CLI `--out` Contract
`run_experiment.py --out <dir>` requires `--out`. It accepts either a non-existent path (created as a new empty directory) or an existing empty real directory, and refuses symlinks (target or parent), regular files, non-empty directories, the experiment tool directory itself, any descendant inside it, or any ancestor above it with exit status `2`, empty stdout, one stderr line, and zero tracebacks.
