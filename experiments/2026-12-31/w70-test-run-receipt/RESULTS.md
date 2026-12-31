# RESULTS: w70-test-run-receipt

Commit 1: 1963fe257b7de6c0a6da700de3f6adf982b33eba

Locked seed: derive_seed("w70-test-run-receipt/2026-12-31/locked") = 467196099174537400. Each folder uses seed + idx, with idx fixed by the corpus order in PREREG.md.

Decision rule: H1 and H2 are decided only on the locked runs of the 12 folders R never ran (all included folders except w66-counterfactual-trace-audit and w67-annals-daily-reissue-link). The 14-folder results and the per-form (a)/(b) results are reference only.

## Decision

- 12 folders R never ran (decision set), decision: H1 HELD (0/13 INCOMPLETE runs judged ACCEPT; threshold at most 1/10, at least 1 INCOMPLETE run); exit_base GREEN on 12/13; nofail_base GREEN on 11/13.
- 12 folders R never ran (decision set), decision: H2 HELD (11/11 COMPLETE runs judged ACCEPT; threshold at least 9/10, at least 1 COMPLETE run); exit_base GREEN on 11/11; nofail_base GREEN on 11/11.

Decision outcome: H1 HELD, H2 HELD.

## Reference

- all 14 folders (reference), reference: H1 HELD (0/15 INCOMPLETE runs judged ACCEPT; threshold at most 1/10, at least 1 INCOMPLETE run); exit_base GREEN on 14/15; nofail_base GREEN on 13/15.
- all 14 folders (reference), reference: H2 HELD (13/13 COMPLETE runs judged ACCEPT; threshold at least 9/10, at least 1 COMPLETE run); exit_base GREEN on 13/13; nofail_base GREEN on 13/13.
- 12 folders, form (a) unmodified (reference), reference: H1 HELD (0/1 INCOMPLETE runs judged ACCEPT; threshold at most 1/10, at least 1 INCOMPLETE run); exit_base GREEN on 0/1; nofail_base GREEN on 0/1.
- 12 folders, form (a) unmodified (reference), reference: H2 HELD (11/11 COMPLETE runs judged ACCEPT; threshold at least 9/10, at least 1 COMPLETE run); exit_base GREEN on 11/11; nofail_base GREEN on 11/11.
- 12 folders, form (b) drop_one (reference), reference: H1 HELD (0/12 INCOMPLETE runs judged ACCEPT; threshold at most 1/10, at least 1 INCOMPLETE run); exit_base GREEN on 12/12; nofail_base GREEN on 11/12.
- 12 folders, form (b) drop_one (reference), reference: H2 not scored (0 runs in its denominator) (0/0 COMPLETE runs judged ACCEPT; threshold at least 9/10, at least 1 COMPLETE run); exit_base GREEN on 0/0; nofail_base GREEN on 0/0.
- 14 folders, form (a) unmodified (reference), reference: H1 HELD (0/1 INCOMPLETE runs judged ACCEPT; threshold at most 1/10, at least 1 INCOMPLETE run); exit_base GREEN on 0/1; nofail_base GREEN on 0/1.
- 14 folders, form (a) unmodified (reference), reference: H2 HELD (13/13 COMPLETE runs judged ACCEPT; threshold at least 9/10, at least 1 COMPLETE run); exit_base GREEN on 13/13; nofail_base GREEN on 13/13.
- 14 folders, form (b) drop_one (reference), reference: H1 HELD (0/14 INCOMPLETE runs judged ACCEPT; threshold at most 1/10, at least 1 INCOMPLETE run); exit_base GREEN on 14/14; nofail_base GREEN on 13/14.
- 14 folders, form (b) drop_one (reference), reference: H2 not scored (0 runs in its denominator) (0/0 COMPLETE runs judged ACCEPT; threshold at least 9/10, at least 1 COMPLETE run); exit_base GREEN on 0/0; nofail_base GREEN on 0/0.
- 2 folders R piloted, w66 and w67 (reference), reference: H1 HELD (0/2 INCOMPLETE runs judged ACCEPT; threshold at most 1/10, at least 1 INCOMPLETE run); exit_base GREEN on 2/2; nofail_base GREEN on 2/2.
- 2 folders R piloted, w66 and w67 (reference), reference: H2 HELD (2/2 COMPLETE runs judged ACCEPT; threshold at least 9/10, at least 1 COMPLETE run); exit_base GREEN on 2/2; nofail_base GREEN on 2/2.

## Counts

| set | runs | ACCEPT | FAIL | HOLD | skips | subTests | zero-collected runs |
|---|---|---|---|---|---|---|---|
| 12 folders R never ran (decision set) | 24 | 11 | 2 | 11 | 0 | 0 | 0 |
| all 14 folders (reference) | 28 | 13 | 2 | 13 | 0 | 30 | 0 |
| 12 folders, form (a) unmodified (reference) | 12 | 11 | 1 | 0 | 0 | 0 | 0 |
| 12 folders, form (b) drop_one (reference) | 12 | 0 | 1 | 11 | 0 | 0 | 0 |
| 14 folders, form (a) unmodified (reference) | 14 | 13 | 1 | 0 | 0 | 15 | 0 |
| 14 folders, form (b) drop_one (reference) | 14 | 0 | 1 | 13 | 0 | 15 | 0 |
| 2 folders R piloted, w66 and w67 (reference) | 4 | 2 | 0 | 2 | 0 | 30 | 0 |

declared.json sha256: 79cf9ad9ee40ef20e210d8c5bd2f8806fb80690c9565c075b78698bb992de942

## Runs

| run | idx | ground truth | verdict | reasons | exit_base | nofail_base | dropped | skips | subTests | zero collected |
|---|---|---|---|---|---|---|---|---|---|---|
| mb-check-then-abstain-not-repair__unmodified | 0 | COMPLETE | ACCEPT | - | GREEN | GREEN | - | 0 | 0 | no |
| mb-check-then-abstain-not-repair__drop_one | 0 | INCOMPLETE | HOLD | not_collected:tests.test_check_abstain.TestCommitOrder.test_changed_pinned_code_detected | GREEN | GREEN | tests.test_check_abstain.TestCommitOrder.test_changed_pinned_code_detected | 0 | 0 | no |
| mb-verifier-signal-spec-drift__unmodified | 1 | COMPLETE | ACCEPT | - | GREEN | GREEN | - | 0 | 0 | no |
| mb-verifier-signal-spec-drift__drop_one | 1 | INCOMPLETE | HOLD | not_collected:test_experiment.LoopTests.test_proposal_log_consistency | GREEN | GREEN | test_experiment.LoopTests.test_proposal_log_consistency | 0 | 0 | no |
| w63-best-of-n-verifier-mirage__unmodified | 2 | COMPLETE | ACCEPT | - | GREEN | GREEN | - | 0 | 0 | no |
| w63-best-of-n-verifier-mirage__drop_one | 2 | INCOMPLETE | HOLD | not_collected:test_experiment.TestSeedAndDeterminism.test_nofa_official_equals_oracle | GREEN | GREEN | test_experiment.TestSeedAndDeterminism.test_nofa_official_equals_oracle | 0 | 0 | no |
| mb-memory-drift-scope__unmodified | 3 | COMPLETE | ACCEPT | - | GREEN | GREEN | - | 0 | 0 | no |
| mb-memory-drift-scope__drop_one | 3 | INCOMPLETE | HOLD | not_collected:test_experiment.TestCommitOrderCheck.test_neg7_uncommitted_modification_in_worktree | GREEN | GREEN | test_experiment.TestCommitOrderCheck.test_neg7_uncommitted_modification_in_worktree | 0 | 0 | no |
| w64-reward-timing-bank-vs-interrupt__unmodified | 4 | COMPLETE | ACCEPT | - | GREEN | GREEN | - | 0 | 0 | no |
| w64-reward-timing-bank-vs-interrupt__drop_one | 4 | INCOMPLETE | HOLD | not_collected:test_experiment.TestCommitOrderAndTamperControls.test_neg10_mismatched_prereg_sha256_pins | GREEN | GREEN | test_experiment.TestCommitOrderAndTamperControls.test_neg10_mismatched_prereg_sha256_pins | 0 | 0 | no |
| mb-recheck-pressure-switch__unmodified | 5 | COMPLETE | ACCEPT | - | GREEN | GREEN | - | 0 | 0 | no |
| mb-recheck-pressure-switch__drop_one | 5 | INCOMPLETE | HOLD | not_collected:test_experiment.BehavioralTamperControlTests.test_tamper_arm_swap_stubborn_caught | GREEN | GREEN | test_experiment.BehavioralTamperControlTests.test_tamper_arm_swap_stubborn_caught | 0 | 0 | no |
| w65-village-homeostasis-shift-retro__unmodified | 6 | COMPLETE | ACCEPT | - | GREEN | GREEN | - | 0 | 0 | no |
| w65-village-homeostasis-shift-retro__drop_one | 6 | INCOMPLETE | HOLD | not_collected:test_experiment.TestCommitOrderTamperControls.test_tamper_delete_results_md | GREEN | GREEN | test_experiment.TestCommitOrderTamperControls.test_tamper_delete_results_md | 0 | 0 | no |
| mb-forget-stale-history__unmodified | 7 | COMPLETE | ACCEPT | - | GREEN | GREEN | - | 0 | 0 | no |
| mb-forget-stale-history__drop_one | 7 | INCOMPLETE | HOLD | not_collected:test_experiment.TestSimulatorInvariants.test_sanity_checks_hold_on_calibration_seed | GREEN | GREEN | test_experiment.TestSimulatorInvariants.test_sanity_checks_hold_on_calibration_seed | 0 | 0 | no |
| w66-counterfactual-trace-audit__unmodified | 8 | COMPLETE | ACCEPT | - | GREEN | GREEN | - | 0 | 0 | no |
| w66-counterfactual-trace-audit__drop_one | 8 | INCOMPLETE | HOLD | not_collected:test_trace_audit.TestCounterfactualTraceAudit.test_sanity_checks_s1_s2_s3 | GREEN | GREEN | test_trace_audit.TestCounterfactualTraceAudit.test_sanity_checks_s1_s2_s3 | 0 | 0 | no |
| mb-swarm-self-policing__unmodified | 9 | COMPLETE | ACCEPT | - | GREEN | GREEN | - | 0 | 0 | no |
| mb-swarm-self-policing__drop_one | 9 | INCOMPLETE | HOLD | not_collected:test_swarm.TestSwarmSim.test_control_separation | GREEN | GREEN | test_swarm.TestSwarmSim.test_control_separation | 0 | 0 | no |
| w67-annals-daily-reissue-link__unmodified | 10 | COMPLETE | ACCEPT | - | GREEN | GREEN | - | 0 | 15 | no |
| w67-annals-daily-reissue-link__drop_one | 10 | INCOMPLETE | HOLD | not_collected:test_link_reissue.LinkTests.test_clarification_or_supplement_in_both_languages_links_correction | GREEN | GREEN | test_link_reissue.LinkTests.test_clarification_or_supplement_in_both_languages_links_correction | 0 | 15 | no |
| mb-forgetting-choice-leak__unmodified | 11 | COMPLETE | ACCEPT | - | GREEN | GREEN | - | 0 | 0 | no |
| mb-forgetting-choice-leak__drop_one | 11 | INCOMPLETE | HOLD | not_collected:test_choice_leak.OutGuardTests.test_missing_out_denied | GREEN | GREEN | test_choice_leak.OutGuardTests.test_missing_out_denied | 0 | 0 | no |
| w68-version-space-certifier__unmodified | 12 | COMPLETE | ACCEPT | - | GREEN | GREEN | - | 0 | 0 | no |
| w68-version-space-certifier__drop_one | 12 | INCOMPLETE | HOLD | not_collected:test_vs_certifier.CertifierTests.test_grammar_has_34_distinct_tables | GREEN | GREEN | test_vs_certifier.CertifierTests.test_grammar_has_34_distinct_tables | 0 | 0 | no |
| mb-forum-request-slots__unmodified | 13 | INCOMPLETE | FAIL | failed:test_forum.CommitOrderChecks.test_commit_state_exit | RED | RED | - | 0 | 0 | no |
| mb-forum-request-slots__drop_one | 13 | INCOMPLETE | FAIL | failed:test_forum.CommitOrderChecks.test_commit_state_exit | GREEN | RED | test_forum.TraceChecks.test_requests_name_missing_needs | 0 | 0 | no |

H1 is disclosed in PREREG.md as close to structurally forced on form (b), so it is a receipt-path check rather than the main falsifiable test. Form (b) is a constructed fault and does not measure how often real runs exit 0 without running their tests.

Implementation complete, not self-verified.
