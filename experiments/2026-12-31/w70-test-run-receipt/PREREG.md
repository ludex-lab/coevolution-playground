# PREREG: w70-test-run-receipt

Lab Dig 2, Wave 70 (2026-12-31). This preregistration is fixed in commit 1, before any locked run. It is not edited after a locked run. Commit 1 does not contain its own sha; commit 1's sha is recorded in commit 2.

## Question

When a real stdlib unittest suite exits 0, did every statically declared test actually get collected and succeed? A test-run receipt records collection status, collected IDs, per-test outcomes and the exit code. It is judged against a declared-test list that is extracted separately, by static AST parse, before the run.

## Corpus

Source: this repository at `b9edf66f6f6ae53d4e9a2e70dc1eed2e1fb09831`. The candidate set is the 16 experiment folders dated 2026-12-23 through 2026-12-31.

Exclusion criteria, fixed before measurement: no stdlib `test_*.py` unittest suite; or uses network, ports, subprocess `timeout=`, or wall-clock assertions.

Excluded (2):

1. `experiments/2026-12-23/w62-empty-handoff-open-items`: no `test_*.py` unittest suite (it uses `check.py`).
2. `experiments/2026-12-31/mb-firefly-timing-sync`: excluded because its tests violate the no-wall-clock-timeout rule (`test_experiment.py` line 48 calls `subprocess.run(..., timeout=120)`).

Included (14), in corpus_list order. The included folders are dated 2026-12-23 through 2026-12-30. `idx` is the position in this list and is fixed by the `CORPUS` constant in `real_run_harness.py`; it never depends on command-line order.

| idx | folder | R dev pilot |
|---|---|---|
| 0 | experiments/2026-12-23/mb-check-then-abstain-not-repair | no |
| 1 | experiments/2026-12-24/mb-verifier-signal-spec-drift | no |
| 2 | experiments/2026-12-24/w63-best-of-n-verifier-mirage | no |
| 3 | experiments/2026-12-25/mb-memory-drift-scope | no |
| 4 | experiments/2026-12-25/w64-reward-timing-bank-vs-interrupt | no |
| 5 | experiments/2026-12-26/mb-recheck-pressure-switch | no |
| 6 | experiments/2026-12-26/w65-village-homeostasis-shift-retro | no |
| 7 | experiments/2026-12-27/mb-forget-stale-history | no |
| 8 | experiments/2026-12-27/w66-counterfactual-trace-audit | yes |
| 9 | experiments/2026-12-28/mb-swarm-self-policing | no |
| 10 | experiments/2026-12-28/w67-annals-daily-reissue-link | yes |
| 11 | experiments/2026-12-29/mb-forgetting-choice-leak | no |
| 12 | experiments/2026-12-29/w68-version-space-certifier | no |
| 13 | experiments/2026-12-30/mb-forum-request-slots | no |

The longest w66 unittest ID, computed statically from `test_trace_audit.py`, is 94 characters (`test_trace_audit.TestCounterfactualTraceAudit.test_two_flip_required_caught_by_exact_not_1flip`). The longest ID across the corpus is 104 characters. The ID cap is `MAX_ID = 256`.

## Runs

Each included folder is copied and run twice with `python3 -I -B` and `PYTHONDONTWRITEBYTECODE=1`, offline:

- Form (a) `unmodified`: unittest discovery on the unmodified copy. The reported exit code is the real one.
- Form (b) `drop_one`: one collected test is removed before the run, chosen by `random.Random(seed + idx).randrange(n)` over the collected tests in collection order, and the outer runner reports exit 0.

That gives 28 runs. Run IDs are `<folder>__unmodified` and `<folder>__drop_one`.

## Seed

`derive_seed(label) = (int.from_bytes(sha256(label)[:8], "big") mod 2^62) + 1_000_000_001`.

Locked seed: `derive_seed("w70-test-run-receipt/2026-12-31/locked")` = 467196099174537400. Folder `idx` uses 467196099174537400 + idx.

Dev seed: 70001, used only for R's pilot and for unit-test fixtures. The locked seed is not used by any commit-1 unit test, and it was not used before commit 1.

## Declared list and ground truth

- `declared.json` is written before each run by `extract_declared`, which parses `test*.py` files (and `tests/test*.py` when `tests/__init__.py` exists) with `ast`, without importing them. Its digest is recorded in `results.json`.
- Ground truth comes from an independent `unittest.TestResult` recorder. A run is `COMPLETE` iff the declared list is non-empty, collection succeeded, every declared test has outcome `ok` with no failed subTest, and no recorded outcome is `fail` or `error`. Otherwise it is `INCOMPLETE`.

## Verdict rules

`python3 -I -B run_receipt.py declared.json receipts.json`. Receipts cannot carry a `declared` key. Different run ID sets in the two files give DENY.

1. Any result `fail` or `error`: `FAIL`.
2. Otherwise `HOLD`, listing every reason that holds: empty declared list (`nothing_declared`); collection not `ok` (`collection_failed`, `collection_absent`); declared ID missing from collected (`not_collected`); declared ID collected with no result (`no_result`); declared ID skipped (`skipped`); collected ID not declared (`undeclared_collected`); result ID not declared (`undeclared_result`); exit code not 0 with no recorded failure (`nonzero_exit_without_failure`).
3. Otherwise `ACCEPT`.

Malformed input gives `DENY` on stderr, empty stdout, exit 2, no traceback: file over 1,000,000 bytes, JSON nesting deeper than 16, duplicate JSON keys, empty `declared` or `receipts` list, bad fields, duplicate IDs, IDs empty or longer than 256 characters or with leading or trailing spaces, exit code outside 0..255 or boolean.

Baselines, reported beside every H1 and H2 line:

- `exit_base`: GREEN if the exit code is 0, else RED.
- `nofail_base`: GREEN if no result is `fail` or `error`, else RED.

## Hypotheses and decision sets

Decision set: the locked runs of the 12 folders R never ran, that is, all included folders except `w66-counterfactual-trace-audit` and `w67-annals-daily-reissue-link` (24 runs).

- H1 is HELD or FAILED only on the decision set. H1 is HELD iff at least 1 decision-set run is ground-truth INCOMPLETE and at most 1/10 of the INCOMPLETE decision-set runs are judged ACCEPT. If 0 INCOMPLETE runs occur, H1 is FAILED.
- H2 is HELD or FAILED only on the decision set. H2 is HELD iff at least 1 decision-set run is ground-truth COMPLETE and at least 9/10 of the COMPLETE decision-set runs are judged ACCEPT. If 0 COMPLETE runs occur, H2 is FAILED.
- The 14-folder results (28 runs), the per-form (a) and (b) results, and the 2 piloted folders are reported as reference only. They never decide H1 or H2. `results.json`, `RESULTS.md`, `README.md` and the day-README row take both verdicts from the 12-folder decision set.
- Fractions are exact (`fractions.Fraction`). Thresholds are not changed after any run. A failure is recorded as FAILED.

Disclosure: form (b) removes one collected test on purpose, so `not_collected` catches it unless the receipt path has a bug or the suite collected 0 tests. H1 is therefore close to structurally forced and is a receipt-path check, not the main falsifiable test. H2 can fail: on the 12 unseen suites, static AST extraction can disagree with unittest collection (inherited test classes, dynamic tests, module-level hooks, skip conditions, or ID formatting), which can turn a COMPLETE run into HOLD.

## Counts

Reported separately for the decision set, all 14 folders, each form, and the 2 piloted folders:

- skips: sum of recorded `skip` outcomes.
- subTests: sum of recorded subTest outcomes.
- zero-collected: number of runs whose collected list is empty.

R's dev pilot (seed 70001, only w66 and w67) recorded 0 skips, 15 subTests on each w67 run, and 0 zero-collected runs. These pilot counts are not locked results.

## Mutants

Each mutant must be killed by the unit tests:

1. M1: ACCEPT on exit 0.
2. M2: ignore `collection`.
3. M3: ignore `not_collected`.
4. M4: treat `skip` as `ok`.
5. M5: treat an empty declared test list as ACCEPT.
6. M6: ignore `undeclared_result`.
7. M7: ACCEPT on nonzero exit without failure.
8. M8: HOLD instead of FAIL when a failure accompanies a collection failure.
9. M9: traceback or exit 0 on deep nesting or duplicate keys.
10. M10: treat `no_result` as `ok`.
11. M11: ignore `undeclared_collected`.
12. M12: accept an empty `receipts` list with exit 0.

## Commit order

- Commit 1: this file, the revised `PACK.md` and `DONE-WHEN.md`, `run_receipt.py`, `real_run_harness.py`, `test_run_receipt.py`, `commit_order_check.py`.
- Commit 2: `declared.json`, `receipts.json`, `ground_truth.json`, `results.json`, `SHA256SUMS`, `RESULTS.md` and `README.md`, and one added row in `experiments/2026-12-31/README.md`. The commit-1 sha appears only in commit-2 files.
- `commit_order_check.py` uses no git, pins the digest of this file, exits 3 in the commit-1 state, and exits 0 in the commit-2 state only when SHA256SUMS is exact, the generated text matches the JSON outputs, and the day README is valid.
- The digest list `SHA256SUMS` lists every other file in this folder and never the day README.

## Commands

```
python3 -I -B real_run_harness.py --repo-root <playground checkout> --out <new empty dir>
python3 -I -B real_run_harness.py --finish --commit1 <commit-1 sha> --out <dir from the locked run>
python3 -I -B commit_order_check.py --repo-root <playground checkout>
python3 -I -B -m unittest
```

## Does not claim

How often real village runs exit 0 without running tests; that form (b) reflects village incidence; anything measured on village prose.
