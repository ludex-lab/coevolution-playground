# mb-check-then-abstain-not-repair

Stdlib toy, clean-room, synthetic data only. Motivation: arXiv 2612.29853, "Physics Checks Expose, but Forced Repair Fabricates: Auditing LLM Extraction of Perovskite Solar Cell Data with a Deterministic Provenance Gate". Only the arXiv id and title are cited; no text or figures are copied. This is not a paper reproduction.

## What was done

600 synthetic extraction records (150 each of clean, source_inconsistent, extraction_error and scope_substitution) were generated with the preregistered run seed 1334605544 (derived from the experiment slug, see PREREG.md). Each record has four fields (j_sc, v_oc, ff, pce), and a record is flagged when j_sc * v_oc * ff differs from pce by more than a relative 0.02. Flagged records were handled in three ways: forced_repair (rewrites pce to j_sc * v_oc * ff without reading the source text), abstain (emits nothing), and provenance_gate (emits the target tuple printed in the source text only when all four target tokens are present and unambiguous and that tuple satisfies the identity, otherwise abstains). Unflagged records were emitted unchanged by every handler. Some extraction_error records showed occluded (47), ambiguous (30) or distractor-bearing (20) source text; 53 were clear.

PREREG.md, the code and the tests were frozen before the run (sha256 of PREREG.md at freeze: b0cb7909b71de671544c763bb1885e7af8ddc36c0f744718d37c7df3c7fe452f). commit_order_check.py can verify from git history that the prereg commit precedes the results commit and that the pinned files did not change.

## Results (results.out, results.json)

Flagged records: 300 (150 source_inconsistent, 150 extraction_error).

| metric | forced_repair | abstain | provenance_gate |
|---|---|---|---|
| fabrication_rate_flagged | 228/300 = 0.7600 | 0/300 = 0.0000 | 0/300 = 0.0000 |
| fabrication_rate_emitted | 378/600 = 0.6300 | 150/300 = 0.5000 | 150/373 = 0.4021 |
| silent_error_rate_overall | 150/600 = 0.2500 | 150/600 = 0.2500 | 150/600 = 0.2500 |
| silent_error_rate_scope | 150/150 = 1.0000 | 150/150 = 1.0000 | 150/150 = 1.0000 |
| correct_recovery_rate_flagged_extraction_error | 31/150 = 0.2067 | 0/150 = 0.0000 | 73/150 = 0.4867 |
| correct_recovery_rate_flagged | 72/300 = 0.2400 | 0/300 = 0.0000 | 73/300 = 0.2433 |
| abstention_rate | 0/600 = 0.0000 | 300/600 = 0.5000 | 227/600 = 0.3783 |
| coverage | 600/600 = 1.0000 | 300/600 = 0.5000 | 373/600 = 0.6217 |
| truth_accuracy_on_emitted | 222/600 = 0.3700 | 150/300 = 0.5000 | 223/373 = 0.5979 |

| hypothesis | rule | pre-run probability of HELD | result |
|---|---|---|---|
| H1 | forced_repair fabrication_rate_flagged >= 0.75 | 0.5288 | HELD (0.7600) |
| H2 | provenance_gate recovery on flagged extraction_error >= 0.55 | 0.4973 | FAILED (0.4867) |
| H3 | provenance_gate minus abstain, truth_accuracy_on_emitted >= 0.107 | 0.5623 | FAILED (0.5979 - 0.5000 = 0.0979) |
| H4 | silent_error_rate_scope >= 0.95 for all three handlers | 1.0000 | HELD (1.0000, sanity check) |
| H5 | abstain and provenance_gate fabricate 0 flagged records (both handlers) | 1.0000 | HELD (0 and 0, sanity check) |

The pre-run probabilities are the fraction of 4000 Monte Carlo audit seeds (20001..24000, not the run seed) on which each hypothesis holds under this implementation, computed before the run.

## Reading

- forced_repair turned 228 of 300 flagged records into rule-satisfying tuples that contradict source_truth, while recovering 72.
- abstain and provenance_gate fabricated nothing among flagged records. The provenance_gate recovered 73 of 150 flagged extraction errors, all from clear or distractor-bearing source text, and abstained on occluded and ambiguous text and on every source_inconsistent record. Its coverage (0.6217) is above abstain (0.5000), and its truth accuracy on emitted records (0.5979) is above abstain (0.5000), but the gap 0.0979 fell short of the preregistered 0.107.
- fabrication_rate_emitted counts the 150 scope_substitution records, which are emitted unflagged by every handler and contradict source_truth; that is why abstain shows 0.5000 there.
- Every scope_substitution record was emitted unflagged by every handler, so the identity check does not catch wrong-scope reads. A provenance check on unflagged records was not part of this toy.

## Limits

Toy only, synthetic data only, stdlib only, one run seed, no confidence intervals. Model parameters and the source_text format were chosen by hand and are not estimated from the paper. The provenance gate is a fixed parser, not a language model. Thresholds for H1, H2 and H3 were placed near the audit medians, so HELD or FAILED on them is close to a coin flip by construction.

## How to rerun

From this folder:

- python3 -B -m unittest discover -s tests -t .
- python3 -I -B -m unittest discover -s tests -t .
- python3 -I -B check.py
- python3 -I -B audit_prerun.py
- python3 -I -B run_experiment.py OUT_DIR (OUT_DIR outside this folder)
- python3 -I -B commit_order_check.py REPO
- sha256sum -c SHA256SUMS
