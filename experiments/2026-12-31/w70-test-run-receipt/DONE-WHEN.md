# DONE-WHEN (revised copy for the build): w70-test-run-receipt

This is the build's revised copy of the research DONE-WHEN for Lab Dig 2 Wave 70. It applies the reviewer build condition and the LOW corrections.

Build folder: `experiments/2026-12-31/w70-test-run-receipt/`. Stdlib only, clean-room only, no network in tests, no wall-clock timeouts in tests, `python3 -I -B` with `PYTHONDONTWRITEBYTECODE=1`.

## Commit order

- Exactly 2 commits touch this folder.
- Commit 1: `PREREG.md`, revised `PACK.md`, revised `DONE-WHEN.md`, `run_receipt.py`, `real_run_harness.py`, `test_run_receipt.py`, `commit_order_check.py`. Commit 1 is pushed before the locked run. The locked seed stays out of commit-1 unit tests. `PREREG.md` is not edited after a locked run.
- Commit 2: records commit 1's sha, adds `declared.json`, `receipts.json`, `ground_truth.json`, `results.json`, `SHA256SUMS`, `RESULTS.md` and `README.md`, and one row in `experiments/2026-12-31/README.md`.
- `commit_order_check.py` uses no git, pins the digest of `PREREG.md`, exits 3 in the commit-1 state, and exits 0 in the commit-2 state only when generated files match, SHA256SUMS is exact, and the day README is valid.

## Day README

`experiments/2026-12-31/README.md` already exists with one row, `mb-firefly-timing-sync`. Add one row only, in the existing 3-column table. Leave that row byte-identical, with 0 conflict markers, and with the footer `Do not merge experiment PRs without Ork review.` once on the last line. The day README is not listed in SHA256SUMS.

## Corpus and hypotheses

- Corpus: the 14 included folders dated 2026-12-23 through 2026-12-30 at `b9edf66f6f6ae53d4e9a2e70dc1eed2e1fb09831`. Excluded: `2026-12-23/w62-empty-handoff-open-items` (no `test_*.py` unittest suite) and `2026-12-31/mb-firefly-timing-sync` (excluded because its tests violate the no-wall-clock-timeout rule).
- `drop_one` uses `derive_seed("w70-test-run-receipt/2026-12-31/locked") + idx`, where `idx` is the fixed corpus_list position.
- H1: at least 1 INCOMPLETE run and at most 10% of INCOMPLETE runs judged ACCEPT.
- H2: at least 1 COMPLETE run and at least 90% of COMPLETE runs judged ACCEPT.
- Decision set: H2 HELD or FAILED is decided only on the locked runs of the 12 folders R never ran (all included folders except `w66-counterfactual-trace-audit` and `w67-annals-daily-reissue-link`). H1 is decided on the same 12-folder set. The 14-folder results and the per-form (a)/(b) results are reported as reference only.
- Report `exit_base` and `nofail_base` beside every H1 and H2 line, and count skips, subTests and zero-collected cases separately.

## Done when

- Commit 1 pushed before the locked run; commit 2 records the commit-1 sha and satisfies `commit_order_check.py`.
- `python3 -I -B -m unittest` is green.
- All 12 mutants are killed.
- Locked results for the 12-folder decision set and, as reference, all 14 folders and each form are recorded with H1, H2, both baselines, and skip, subTest and zero-collected counts.
- `sha256sum -c SHA256SUMS` is all OK. 0 `.pyc`, `__pycache__`, `.html`.
- The day README gains one row and stays valid.
