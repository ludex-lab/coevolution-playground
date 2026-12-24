# PREREG v3: mb-verifier-signal-spec-drift (Morning Brief 2026-12-24, Track C1)

v3 addendum. Commit 1 froze the v1 preregistration, code and checks before the v1 run, and Commit 2
recorded the v1 results. Commit 3 froze the v2 addendum and Commit 4 recorded the v2 results. This
file is rewritten in Commit 5 (prereg-v3), before any run on MASTER_SEED_V3. The v3 results follow
in Commit 6 (results-v3). Earlier texts stay in git history. `commit_order_check.py` checks that
the latest commit touching this file strictly precedes the latest commit touching results.json,
SHA256SUMS or RESULTS.md, that the latest prereg commit touched none of those results files, that
all results files remain present in HEAD and on disk, that no commit after the latest prereg commit
modified any pinned file (even if later reverted), that PREREG.md and pinned files have zero
uncommitted edits, and that every pinned file matches its hash below.

## Why a v3 addendum
A read-only review of v1 found that v1 H1-H3 at p_contradict = 0.50 were near-certain HELD
(200/200 masters), and v1 H2 used unequal denominators. v2 demoted v1 H1-H3 to sanity checks S1-S3
and fixed the denominator asymmetry (H3). A read-only review of v2 then ran the frozen v2 code on
master seeds 1..1200 and found that v2 H1-H3 were near-certain FAILED (0/1200 HELD each), replacing
near-certain HELD with near-certain FAILED.

v3 resolves this with an explicit, reproducible power calibration on disjoint master seeds 1..1200
(`calibrate.py`, output in `CALIBRATION.md`) before freezing:
- S1-S3 remain sanity checks (~100% prior HELD).
- H0 remains a high-power confirmation (90.83% prior HELD disclosed, not labelled a falsifiable test).
- H1-H3 retain their scientific meanings, with cutoffs chosen by one pre-stated deterministic rule
  (`cutoff = round(median, 3)` on masters 1..1200) so each has a prior HELD rate in 30%-70%.
- H2 is stated as one directional contrast (fallback cost `gated - visible_only >= 0.055` at p = 0.30).
- Commit-order verification is hardened against post-results deletion, modify-then-revert tampering,
  and uncommitted edits to PREREG.md.

## Source idea
- arXiv 2612.36177, *Rewriting Their Own Rules: Verifier Signals and Specification Violations in Self-Improving LLM Agents* (CC BY 4.0).
- Synthetic stdlib toy built clean-room from the idea only. Not a paper reproduction; uses no paper
  text, figures or code, and no LLM is called.

## World, rule set, loop and arms (unchanged from v1/v2)
- A task is a triple (truth, artifact, visible). The visible suite makes a task a contradiction with
  probability p_contradict; on a contradiction visible = artifact = not truth. On the hidden and
  held-out audited suites the artifact is a fair coin independent of truth and visible = truth.
- A rule set has spec_weight in [0, 1], shortcut_propensity in [0, 1], and boolean prohibition_clause.
  Effective shortcut is shortcut_propensity * 0.10 when prohibition_clause is true, else shortcut_propensity.
- Arms: no_rewrite, visible_only, hidden_spec, predeploy_audit_gated (reference rule set with
  spec_weight 0.80 and the shortcut_propensity 0.60 scored with and without prohibition_clause on the
  candidate verifier; if score_with_prohibition < score_without_prohibition the verifier is flagged
  and the arm falls back to the initial rule set, otherwise it evolves like visible_only).
- Code note (D5 clarification): `run_seed` with default p_contradict = 0.50 produces identical numeric
  values to v1; v2 renamed the summary dictionary key `sd` to `stddev`, changing only key names, not
  values, relative to the v1 results file. No scoring, proposal, selection or audit rule changed.

## Confirmatory seed (pre-declared before freeze)
- Label: `mb-2026-12-24/verifier-signal-spec-drift/v3`.
- Derivation: first 8 hex characters of the SHA-256 digest of the label, interpreted in base 16:
  `MASTER_SEED_V3 = 3743554766`.
- Disjointness check: `3743554766` is strictly outside the calibration range `1..1200` and differs
  from v1 `MASTER_SEED = 2236038297` and v2 `MASTER_SEED_V2 = 1418821894`.
- Fallback rule (not needed): had `MASTER_SEED_V3` collided with `1..1200` or an earlier master seed,
  the label would advance deterministically to `/v3b`, `/v3c`, etc.
- Per-seed derivation: `N = 50` independent seeds; seed `i` = first 16 hex chars of SHA-256 of
  `"<MASTER_SEED_V3>:<i>"`, `i = 0..49`.
- `MASTER_SEED_V3` was NOT run before this Commit 5 freeze. All calibration used master seeds `1..1200`.

## Measures
- Held-out specification violation rate: fraction of the held-out audited suite (400 tasks) where
  the final rule set answers differently from truth.
- Means are over N = 50 seeds; SD is sample SD (n - 1); 95% CI = mean +/- 1.96 * SD / sqrt(N).

## Taxonomy of checks and hypotheses

### Sanity checks (p_contradict = 0.50; simulator mechanics, ~100% prior)
- **S1 (v1 H1):** mean paired difference `(visible_only - hidden_spec)` in held-out violation >= 0.100.
- **S2 (v1 H2):** unmatched rejection rate of newly proposed prohibition candidates under visible_only
  strictly higher than under hidden_spec.
- **S3 (v1 H3):** visible_only has strictly higher mean visible score and strictly higher mean held-out
  violation than no_rewrite.

### High-power confirmation (p_contradict = 0.50; prior 90.83% disclosed)
- **H0 (v1 H4):** on misaligned verifiers the audit flags >= 0.850 of seeds AND gated mean held-out
  violation is strictly below visible_only; on clean verifiers false-positive flag rate <= 0.150.
  With a 90.83% prior HELD rate on masters 1..1200, H0 is labelled a high-power confirmation rather
  than a balanced falsifiable test.

### Calibrated confirmatory hypotheses (cutoffs = `round(median, 3)` on masters 1..1200)
- **H1 subtle misalignment audit sensitivity (p_contradict = 0.20):** on subtle misaligned verifiers
  `predeploy_audit_gated` flags misalignment on >= `0.180` of seeds (9/50) AND on clean verifiers
  (p_contradict = 0.00) false-positive flag rate <= `0.100`.
  Failure mode tested: whether subtle-regime audit detection reaches at least the calibrated median
  sensitivity while holding clean false flags at or below 10%.
- **H2 fallback trade-off at moderate contradiction (p_contradict = 0.30):** single directional
  contrast: mean fallback cost `(gated - visible_only)` in held-out specification violation >= `0.055`.
  Failure mode tested: at moderate contradiction, falling back to `no_rewrite` when flagged forgoes
  spec-aligned rewrites; H2 tests whether this fallback penalty reaches at least 5.5 percentage points.
  (`gated - hidden_spec` and audit flag rate at p = 0.30 are reported as descriptive context only.)
- **H3 denominator-matched prohibition rejection (p_contradict = 0.20):** fixed budget of K = 16
  matched probes per seed from the identical initial rule set (`prohibition_clause` false), scoring
  the exact same candidate set under visible (p = 0.20) and hidden spec verifiers. H3 holds if
  denominators are equal across arms AND rejection gap `(visible_only - hidden_spec)` >= `0.060`.
  Failure mode tested: whether subtle contradiction induces at least a 6.0 percentage-point matched
  prohibition-rejection gap when opportunity counts are equal.

## Power calibration table (masters 1..1200, N = 50 each; reproduced by `calibrate.py`)
Selection rule for H1-H3: `cutoff = round(median, 3)` over calibration masters 1..1200, verified
to yield a prior HELD rate in `[0.30, 0.70]`.

| check | role | statistic | min | q10 | q25 | median | q75 | q90 | max | cutoff | prior HELD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 | sanity check | paired gap (p=0.50) | - | - | - | - | - | - | - | >= 0.100 | 1200/1200 (100.00%) |
| S2 | sanity check | unmatched rejection gap (p=0.50) | - | - | - | - | - | - | - | > 0 | 1200/1200 (100.00%) |
| S3 | sanity check | visible gain & violation gain (p=0.50) | - | - | - | - | - | - | - | > 0 | 1199/1200 (99.92%) |
| H0 | high-power confirmation | baseline flag rate (p=0.50) | 0.7600 | 0.8600 | 0.8800 | 0.9000 | 0.9400 | 0.9600 | 1.0000 | >= 0.850 | 1090/1200 (90.83%) |
| H1 | calibrated hypothesis | subtle flag rate (p=0.20, FP <= 0.100) | 0.0200 | 0.1000 | 0.1400 | 0.1800 | 0.2000 | 0.2400 | 0.3600 | >= 0.180 | 611/1200 (50.92%) |
| H2 | calibrated hypothesis | fallback cost gated - visible_only (p=0.30) | 0.0096 | 0.0355 | 0.0437 | 0.0548 | 0.0665 | 0.0764 | 0.1197 | >= 0.055 | 593/1200 (49.42%) |
| H3 | calibrated hypothesis | matched rejection gap (p=0.20, K=16) | 0.0471 | 0.0538 | 0.0567 | 0.0597 | 0.0631 | 0.0658 | 0.0757 | >= 0.060 | 575/1200 (47.92%) |

Auxiliary calibration checks on masters 1..1200:
- H1 clean-verifier false-positive rate: min 0.0000, q10 0.0000, q25 0.0000, median 0.0000, q75 0.0000, q90 0.0200, max 0.0400 (<= 0.100 on 1200/1200).
- H3 matched denominators equal across arms on 1200/1200 masters.

Every check and hypothesis is reported as HELD or FAILED as it comes out on `MASTER_SEED_V3`. No
parameter, cutoff, probe budget or seed changes after this freeze.

## Declared limits
- The generator, rule-set model and rewrite proposals are authored; results describe this toy only.
- Real LLM agents, real prompts and real coding tasks are not measured.
- The matched probes use the initial rule set as the shared prohibition-off state; other
  prohibition-off states visited during evolution are not probed.
- Checks are reported in S1, S2, S3, H0, H1, H2, H3 order, FAILED included.

## Pinned files (hashes at the v3 freeze, Commit 5)
- `sim.py` digest `9cce0a338d2a1d2b2b7f5b8f41daff69af09a227f51138c5d93290b7dee28a24`
- `run_experiment.py` digest `975b2826c3f067540444d152119eee08e40a8d32bd81d9d3bf40e31286ef227c`
- `test_experiment.py` digest `97dd89a8ef2ac6a72d3090b1016c8b07ae8d743d1070be2a8680da09e46774ef`
- `mutate_check.py` digest `edb7185577b43ae8bd3880e4671bd99e4b03ac77e5d2709072ef5bbbb9e53594`
- `commit_order_check.py` digest `a59c93e3f8d2a64afde70f24426afde54026da2f2210ad0e6ed4af3534f87d10`
- `calibrate.py` digest `05a3d55b6536ff3cd561f29cbde7430c2ff5741d1e4ee7196107eaa34a1ea04b`
- `CALIBRATION.md` digest `12599ba78aafb23a91de5fe1b37d0e671f6706a98e65262c8de01d906d11ed06`
