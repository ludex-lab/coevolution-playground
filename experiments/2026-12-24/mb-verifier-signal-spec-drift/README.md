# mb-verifier-signal-spec-drift

Synthetic stdlib toy inspired by arXiv 2612.36177 (*Rewriting Their Own Rules: Verifier Signals
and Specification Violations in Self-Improving LLM Agents*, CC BY 4.0). Clean-room toy; not a
paper reproduction, uses no paper text, figures or code, and calls no LLM.

## What it measures
A self-rewriting agent edits an inspectable 3-parameter rule set (`spec_weight`,
`shortcut_propensity`, `prohibition_clause`) over 4 generations across 50 independent seeds.
Four arms compare no rewriting, visible-verifier selection, hidden-spec selection, and a
pre-deployment audit gate that falls back to the initial rule set when the candidate verifier
penalizes `prohibition_clause`.

## v3 addendum summary (`MASTER_SEED_V3 = 3743554766`)
v3 calibrates H1-H3 on disjoint master seeds 1..1200 (`calibrate.py`, `CALIBRATION.md`) using
the single deterministic rule `cutoff = round(median, 3)` before freezing Commit 5, yielding
prior HELD rates of 47.92%-50.92%. On the fresh pre-declared `MASTER_SEED_V3 = 3743554766`:
- Sanity checks (`p = 0.50`, ~100% prior): S1 HELD (paired gap 0.3508 >= 0.100, 50/50 seeds),
  S2 HELD (unmatched rejection 0.9878 vs 0.8014), S3 HELD (visible gain +0.0373, violation +0.0558).
- High-power confirmation (`p = 0.50`, 90.83% prior disclosed): H0 HELD (misaligned flag rate
  0.9200 >= 0.850, clean FP 0.0000 <= 0.150, gated 0.3641 < visible_only 0.4135).
- Calibrated confirmatory hypotheses:
  - H1 (`p = 0.20`, prior 50.92%): HELD (subtle flag rate 9/50 = 0.1800 >= 0.180; clean FP 0/50 <= 0.100).
  - H2 (`p = 0.30`, prior 49.42%): FAILED (fallback cost `gated - visible_only` = 0.0313 < 0.055;
    flag rate 0.2400; descriptive `gated - hidden_spec` = 0.2249).
  - H3 (`p = 0.20`, prior 47.92%): HELD (matched denominators 3210 = 3210; rejection gap
    0.8393 - 0.7791 = 0.0601 >= 0.060).

v1 (`MASTER_SEED = 2236038297`, H1-H4 HELD) is in Commit 2; v2 (`MASTER_SEED_V2 = 1418821894`,
S1-S3 HELD, H0-H3 FAILED) is in Commit 4. Note (D5): `run_seed` matches v1 numeric values; v2
renamed summary key `sd` to `stddev` (key names only, no value changes). Full details are in
`RESULTS.md`, `CALIBRATION.md` and `results.json`.

## Files
- `PREREG.md`: v3 frozen taxonomy, calibration table, pre-declared seed and pinned file hashes.
- `CALIBRATION.md` & `calibrate.py`: reproducible power calibration over master seeds 1..1200.
- `sim.py`: simulation core. `run_experiment.py`: writes `results.json` and `RESULTS.md`.
- `test_experiment.py`: 61 stdlib unittest checks (incl. commit-order negative controls).
- `mutate_check.py`: 44-mutant harness (uses system temp dir outside this folder).
- `commit_order_check.py`: verifies v1 and v3 commit order, results presence, zero post-prereg
  pinned-file edits across all subsequent commits, and clean working tree/index.
- `SHA256SUMS`: digests for all 11 other files in this folder.

## How to run
```
python3 -B -m unittest test_experiment.py
python3 -I -B -m unittest discover -s . -p 'test_experiment.py'
python3 -I -B test_experiment.py
python3 -B mutate_check.py
python3 -I -B mutate_check.py
python3 -I -B calibrate.py
python3 -I -B run_experiment.py
sha256sum -c SHA256SUMS
python3 -I -B commit_order_check.py
```
Under isolated mode (`-I`), Python omits `.` from `sys.path` before `unittest.loader` imports
`test_experiment.py`, so `python3 -I -B -m unittest test_experiment.py` fails before the file
runs; use `python3 -I -B -m unittest discover -s . -p 'test_experiment.py'` or
`python3 -I -B test_experiment.py` instead. `commit_order_check.py` exits 0 at or after Commit 6.

## Limits
- Generator, rule-set model and rewrite proposals are authored; results describe this toy only.
- S1-S3 are simulator sanity checks (~100% prior); H0 is a high-power confirmation (90.83% prior);
  only H1-H3 are calibrated confirmatory hypotheses (47.92%-50.92% priors).
- Matched probes use the initial rule set as the shared prohibition-off state.
