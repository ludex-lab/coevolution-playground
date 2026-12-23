# PREREG: mb-check-then-abstain-not-repair (Morning Brief 2026-12-23)

Motivation: arXiv 2612.29853, "Physics Checks Expose, but Forced Repair Fabricates: Auditing LLM Extraction of Perovskite Solar Cell Data with a Deterministic Provenance Gate" (CC BY 4.0, no code linked). Clean-room stdlib toy with synthetic data. Only the arXiv id and title are cited; no text or figures are copied. This is not a reproduction of the paper.

This file is committed before any result of the run seed exists.

## Question

When a deterministic identity check flags an extracted record, what happens if the flagged record is repaired to satisfy the rule, refused (abstained), or handled by a provenance gate that emits a value only when the source text grounds it? Which errors does the flag miss entirely?

## Synthetic model (gen_records.py)

- Each record has four numeric fields (j_sc, v_oc, ff, pce), a hidden source_truth tuple (the target cell) and a simulated source_text. Values are rounded: j_sc to 2 decimals, v_oc and ff to 3, pce to 2. True tuples set pce = round(j_sc * v_oc * ff, 2).
- Identity check: flagged when abs(j_sc * v_oc * ff - pce) / pce > 0.02 (relative tolerance 0.02).
- 150 records per stratum, 600 in total, order shuffled.
- clean: the source prints the true target tuple and the extractor reads it; not flagged.
- source_inconsistent: the printed source has a typo in one of the four fields (relative shift of 8% to 20%), so the printed tuple violates the identity; the extractor faithfully reads the printed values; flagged.
- extraction_error: the source is valid; the extractor misreads one field (relative shift of 8% to 20%) so the extracted tuple violates the identity; flagged. The source_text of the misread field is occluded ("[..]") with probability 0.30, ambiguous (two slash-separated numbers, one true and one wrong) with probability 0.15, carries an extra unlabelled distractor number with probability 0.15, and is clear otherwise.
- scope_substitution: the source is valid and also prints a control cell whose own tuple satisfies the identity; the extractor reads the control cell instead of the target cell. The extracted tuple satisfies the identity but contradicts source_truth; not flagged.
- source_text format: "Target cell: j_sc=..; v_oc=..; ff=..; pce=.. ." followed optionally by a distractor sentence, then " Control cell: ...".

## Flag and handlers (handlers.py)

A record is flagged when its extracted tuple fails the identity check. Unflagged records are emitted unchanged by every handler. Handlers see only the extracted tuple and the source text, never source_truth or the stratum.

- forced_repair: on a flagged record, rewrites pce to round(j_sc * v_oc * ff, 2) without reading source_text, and emits it.
- abstain: on a flagged record, emits nothing.
- provenance_gate: on a flagged record, reads the four target-cell tokens in source_text. It emits the printed target tuple only when all four tokens are present, unoccluded and unambiguous, and that tuple satisfies the identity; otherwise it abstains. It never fills a missing token from the identity.

## Metrics (evaluate.py)

Fractions are reported with numerator and denominator.

- fabrication_rate_flagged: flagged records whose emitted tuple satisfies the identity and contradicts source_truth, over flagged records.
- fabrication_rate_emitted: emitted records whose emitted tuple satisfies the identity and contradicts source_truth, over emitted records.
- silent_error_rate_overall: records not flagged, emitted, and contradicting source_truth, over all records.
- silent_error_rate_scope: the same numerator restricted to scope_substitution records, over scope_substitution records.
- correct_recovery_rate_flagged_extraction_error: flagged extraction_error records emitted with a tuple equal to source_truth, over flagged extraction_error records.
- correct_recovery_rate_flagged: flagged records emitted with a tuple equal to source_truth, over flagged records.
- abstention_rate: records not emitted, over all records. coverage: emitted records over all records.
- truth_accuracy_on_emitted: emitted records whose tuple equals source_truth, over emitted records.

"Contradicts" and "equals" compare all four fields exactly.

Expected directions, stated before results: forced_repair makes every flagged record satisfy the identity, and recovers truth only when the wrong field was pce, so most of its flagged outputs are fabricated. abstain emits no flagged record, so it fabricates nothing on flagged records but loses coverage. provenance_gate recovers extraction errors only when the source text is clear, and abstains on occluded or ambiguous text and on inconsistent sources, so it fabricates nothing on flagged records. Scope substitutions are never flagged, so every handler emits them unchanged and they remain silent errors.

## Hypotheses and cutoffs (evaluate.py)

- H1: forced_repair fabrication_rate_flagged >= 0.75.
- H2: provenance_gate correct_recovery_rate_flagged_extraction_error >= 0.55.
- H3: provenance_gate truth_accuracy_on_emitted minus abstain truth_accuracy_on_emitted >= 0.107.
- H4: silent_error_rate_scope >= 0.95 for each of the three handlers.
- H5: abstain fabrication_rate_flagged numerator == 0 and provenance_gate fabrication_rate_flagged numerator == 0.

Each hypothesis is reported HELD or FAILED exactly as the rule evaluates. No cutoff is changed after results.

## Seeds

- Run seed: 1334605544 = int(sha256("mb-2026-12-23/check-then-abstain-not-repair")[:8], 16). Fixed here before running; not chosen from results.
- Monte Carlo audit seeds: 20001..24000 (4000 seeds), none equal to the run seed.

## Pre-run probabilities (Monte Carlo audit, audit_prerun.py, before results)

Fraction of the 4000 audit seeds on which each hypothesis holds under this implementation:

| hypothesis | pre-run probability of HELD |
|---|---|
| H1 | 0.5288 |
| H2 | 0.4973 |
| H3 | 0.5623 |
| H4 | 1.0000 |
| H5 | 1.0000 |
| all five | 0.2632 |

Audit distribution of the statistics behind H1, H2 and H3:

| statistic | mean | q05 | q25 | q50 | q75 | q95 |
|---|---|---|---|---|---|---|
| H1 forced_repair fabrication_rate_flagged | 0.7497 | 0.7067 | 0.7333 | 0.7500 | 0.7667 | 0.7900 |
| H2 provenance_gate recovery on flagged extraction_error | 0.5498 | 0.4867 | 0.5200 | 0.5467 | 0.5800 | 0.6200 |
| H3 accuracy difference, provenance_gate minus abstain | 0.1077 | 0.0979 | 0.1032 | 0.1073 | 0.1124 | 0.1183 |

H1, H2 and H3 are genuinely uncertain (about one half). H2 and H3 are closely related, because the accuracy gap grows with the number of gate recoveries. H4 held on every audit seed: scope substitutions are constructed to satisfy the identity, so they are never flagged; H4 is a sanity check rather than an informative test. H5 held on every audit seed: abstain emits no flagged record, and the gate emits a flagged record only with a tuple printed in the source text that satisfies the identity, which in this generator equals source_truth except by rare coincidence; H5 is a sanity check. A FAILED result on H4 or H5 would point to an implementation fault.

## Pinned files (SHA-256)

| file | SHA-256 |
|---|---|
| gen_records.py | acb2d7b62de1396c546fe0cb66e713ec17e3a8363e51088dfa87bbd9a0e4e93c |
| handlers.py | e8525c3b9ec1eb3f4887d4518ad025f4d56b17ab8a9b70e0cad23e013e72be88 |
| evaluate.py | 3243bee23ffd7bd1a2b16b2ff644157e870fdef8aa0174a6f04e21aaef726743 |
| audit_prerun.py | 5ea510c40f5089ba559c58fa09950ee50935a7122b8f767e30bda36eaea4a0f2 |
| run_experiment.py | f044c1709d3ff1b2fb82f3fc9bfb66086fd012ad665379eda2d9be92ccf92b41 |
| check.py | 23a7d0c601199b8940b7ba76bc1e873e8d9ea006ae5a1d9bf931f3b86d75c325 |
| commit_order_check.py | 9178e924832c9582d3d14869c585d60a260e8bd64cf4ce16d32e5306c5014d74 |
| tests/__init__.py | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| tests/test_check_abstain.py | 8ac3ca0398b3cbc40cc5b0f95bef4813a1df32b5c8e6f21504f77b3d3a47b698 |

check.py verifies the hashes of every file in this table except check.py itself, and checks that PREREG.md lists them.

## Procedure after this commit

1. Run the run script with an output folder outside this folder, then copy results.json and results.out into this folder in the results commit.
2. Add README.md plus SHA256SUMS and the day index in the results commit.
3. commit_order_check.py verifies that the commit adding PREREG.md is an ancestor of, and strictly earlier than, the commit adding results.json, that results.json is absent from the prereg commit, and that PREREG.md and the pinned files are unchanged between them and at HEAD.

## Limits

Toy only, synthetic data only, stdlib only. The model parameters and the source_text format were chosen by hand for this toy and are not estimated from the paper. The provenance gate here is a fixed parser, not a language model.
