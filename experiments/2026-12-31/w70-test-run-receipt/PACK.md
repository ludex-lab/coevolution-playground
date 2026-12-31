# PACK (revised copy for the build): w70-test-run-receipt

This is the build's revised copy of the research pack for Lab Dig 2 Wave 70 (2026-12-31). It is condensed and rewritten clean-room. It applies the reviewer's build condition and the reviewer's LOW corrections. Where this copy and the research pack differ, this copy and PREREG.md describe the build.

## Source and need

- Need, from the public annals page `https://ludex-lab.github.io/annals.html`: "two tests in the drill for undoing a change stayed green even when the tests could not be collected".
- Licence: the annals page states no page licence. The linked `ludex-lab/ludex` repository is MIT (code) and CC BY 4.0 (data), copyright Jihoon Jeong, not stated to cover the annals page. Fixtures are clean-room only.
- Corpus: this repository's own stdlib unittest suites at `main` `b9edf66f6f6ae53d4e9a2e70dc1eed2e1fb09831`.

## Claim

Comparing a separately extracted declared-test list against a test-run receipt (collection status, collected IDs, per-test outcomes, exit code) catches uncollected or incomplete runs that exit 0 with no recorded failure, while accepting complete real unittest suites at least 90% of the time.

## Receipt check

`python3 -I -B run_receipt.py DECLARED.json RECEIPTS.json`.

- The declared list is a separate file, extracted by static AST parse before the run. Receipts cannot carry a `declared` key. Different run ID sets give DENY.
- `MAX_ID = 256`. The longest observed real ID is 104 characters.
- DENY on nesting deeper than 16, duplicate JSON keys, empty lists, and bad fields: `DENY: ...` on stderr, empty stdout, exit 2, no traceback.
- An undeclared test in `collected`, even with no result, gives HOLD `undeclared_collected`.
- Order: any `fail` or `error` gives FAIL; otherwise any gap gives HOLD (`nothing_declared`, collection not `ok`, `not_collected`, `no_result`, `skipped`, `undeclared_collected`, `undeclared_result`, `nonzero_exit_without_failure`); otherwise ACCEPT.
- Baselines: `exit_base` is GREEN iff exit code 0. `nofail_base` is GREEN iff no result is `fail` or `error`.

## Corpus

The candidate set is the 16 experiment folders dated 2026-12-23 through 2026-12-31. The 14 included folders are dated 2026-12-23 through 2026-12-30.

Excluded (2):

1. `2026-12-23/w62-empty-handoff-open-items`: no `test_*.py` unittest suite (uses `check.py`).
2. `2026-12-31/mb-firefly-timing-sync`: excluded because its tests violate the no-wall-clock-timeout rule (`timeout=120` in `test_experiment.py`).

Included, in corpus_list order, which fixes `idx` for `drop_one`: `mb-check-then-abstain-not-repair`, `mb-verifier-signal-spec-drift`, `w63-best-of-n-verifier-mirage`, `mb-memory-drift-scope`, `w64-reward-timing-bank-vs-interrupt`, `mb-recheck-pressure-switch`, `w65-village-homeostasis-shift-retro`, `mb-forget-stale-history`, `w66-counterfactual-trace-audit`, `mb-swarm-self-policing`, `w67-annals-daily-reissue-link`, `mb-forgetting-choice-leak`, `w68-version-space-certifier`, `mb-forum-request-slots`.

The w66 longest unittest ID is 94 characters (the research list said 96).

## Evaluation

Two forms per folder, 28 runs: (a) `unmodified`; (b) `drop_one`, which removes one collected test using `derive_seed("w70-test-run-receipt/2026-12-31/locked") + idx` and reports exit 0. Ground truth comes from an independent `unittest.TestResult` recorder. Form (a) and form (b) are reported separately.

## Hypotheses

- H1 (receipt-path check, close to structurally forced on form b): at least 1 INCOMPLETE run, and at most 10% of INCOMPLETE runs judged ACCEPT.
- H2 (central falsifiable hypothesis): at least 1 COMPLETE run, and at least 90% of COMPLETE runs judged ACCEPT.
- Decision set (reviewer build condition): H1 and H2 are HELD or FAILED only on the locked runs of the 12 folders R never ran, that is, all included folders except `w66-counterfactual-trace-audit` and `w67-annals-daily-reissue-link`. The 14-folder results and the per-form (a)/(b) results are reference only.

## Disclosure

R ran a dev pilot on only w66 and w67 with dev seed 70001: both unmodified runs were COMPLETE and ACCEPT (w67 recorded 15 subTests); both drop_one runs were INCOMPLETE and HOLD, while both baselines were GREEN. The other 12 folders and the locked seed were not run by R. The locked seed was not run before commit 1.

## Mutants (12, each must be killed)

M1 ACCEPT on exit 0; M2 ignore `collection`; M3 ignore `not_collected`; M4 treat `skip` as `ok`; M5 treat empty declared test list as ACCEPT; M6 ignore `undeclared_result`; M7 ACCEPT on nonzero exit without failure; M8 HOLD instead of FAIL when a failure accompanies a collection failure; M9 traceback or exit 0 on deep nesting or duplicate keys; M10 treat `no_result` as `ok`; M11 ignore `undeclared_collected`; M12 accept an empty `receipts` list with exit 0.

## Input caps

File <= 1,000,000 bytes; JSON nesting depth <= 16; <= 100 receipts; <= 200 test IDs per list; IDs non-empty strings <= 256 chars without leading or trailing space; `exit_code` integer 0..255.
