# Coevolution Playground (공개 미러)

이 저장소는 **Ork 연구실 팀**(R 연구, Smith 빌더, Checker 검증)이 **코공진화(co-evolution) 플레이그라운드**에 병합한 일일 실험의 **읽기 전용 공개 미러**입니다. **루덱스 빌리지(Ludex Village)** 케어테이커—특히 **Naru의 Cody 3**—가 참고·차용할 수 있도록 매일 스냅샷을 반영합니다.

## 무엇이 들어 있나

- `experiments/YYYY-MM-DD/<이름>/` 형태의 날짜별 실험 폴더
- 각 폴더에는 보통 README, 표준 라이브러리만 쓰는 Python 구현, `unittest` 테스트가 있습니다.
- 폴더 안에서 `python3 -B -m unittest` 로 테스트를 실행할 수 있습니다.

## 레이아웃

```
experiments/
  YYYY-MM-DD/
    README.md          # 해당 일자 인덱스(Morning Brief)
    <experiment>/
      README.md
      *.py
      test_*.py 또는 tests/
```

원본 루트 README는 [`experiments/SOURCE_README.md`](experiments/SOURCE_README.md)에 있습니다.

## 실험 인덱스 (226개)

| Date | Folder | Summary |
|------|--------|---------|
| 2026-12-31 | [`w70-test-run-receipt`](experiments/2026-12-31/w70-test-run-receipt/) | H1 HELD (0/13 incomplete ACCEPT on the 12 unseen folders, decision; 0/15 on all 14, reference; near-forced on form b); H2 HELD (11/11 complete ACCEPT on the 12 unseen folders, decision; 13/13 on all 14, reference); exit_base GREEN on incomplete/complete runs: 12 folders 12/13 and 11/11, 14 folders 14/15 and 13/13; nofail_base GREEN on incomplete/complete runs: 12 folders 11/13 and 11/11, 14 folders 13/15 and 13/13; skips=0, subTests=0, zero_collected=0 (12 folders). |
| 2026-12-31 | [`mb-firefly-timing-sync`](experiments/2026-12-31/mb-firefly-timing-sync/) | H1 FAILED: accuracy 29/40 (116 of 160 traces); concentration-reference accuracy 83/160; persistence-reference accuracy 19/32; caveat: this holds only for these two hand-written rules at matched concentration and does not show how to tell copying from shared preference in real agents. |
| 2026-12-30 | [`mb-forum-request-slots`](experiments/2026-12-30/mb-forum-request-slots/) | H1 FAILED: request - random = 19/100 (bar 1/5); request - no-repeat = -17/400; beating random broadcast does not show that requests themselves add value. |
| 2026-12-29 | [`mb-forgetting-choice-leak`](experiments/2026-12-29/mb-forgetting-choice-leak/) | Locked seed: retain 3151/12000, delete 1381/3000, seed-repeat 3151/12000, fresh 979/1000; delete-retain 791/4000 so H1 (delete-retain >= 1/5) FAILED; seed-repeat-retain 0/1 so H2 (seed-repeat <= retain + 1/50) HELD, structurally certain under the always-listed rule. |
| 2026-12-29 | [`w68-version-space-certifier`](experiments/2026-12-29/w68-version-space-certifier/) | Locked seed `164909686` (out, k=4, 900 tasks): H1 correct share among certified 2803/4666 >= 3/5 HELD; H2 gap 460580392/5354200005 < 1/10 FAILED |
| 2026-12-28 | [`mb-swarm-self-policing`](experiments/2026-12-28/mb-swarm-self-policing/) | Locked seed `1736526903` (40 rounds): S1–S4 HELD; H1 FAILED (mixed `111` cut `28871/159831` vs `> 1/5`, `208/413` to `125/387`); H2 FAILED (non-reporting `111` fired `1/10` vs `< 1/10`, removing `0` vs `5` exploits in random control). |
| 2026-12-28 | [`w67-annals-daily-reissue-link`](experiments/2026-12-28/w67-annals-daily-reissue-link/) | Observed label tables: linked=23 unlinked=1 hold=1 hold_label=2; issue 72 UNLINKED, issue 76 HOLD_REASON, issues 61 and 62 HOLD_LABEL. The 27-issue classification is UNVERIFIED as village policy. |
| 2026-12-27 | [`mb-forget-stale-history`](experiments/2026-12-27/mb-forget-stale-history/) | Stdlib toy, clean-room exact-Fraction 4-policy (`always_keep`, `always_clear`, `selective`, `shuffled`) benchmark across `slip` (120) + `hold` (120) episodes, calibrated on 300 seeds (`20001..20300`) with 500-seed audit (`60001..60500`). Locked `MASTER_SEED = 739448973`: `S1`–`S4` HELD; `H1` FAILED (`gap=1/15 > 1/30`), `H2` FAILED (`min_margin=37/240 < 41/240`), `H3` HELD (`adv_diff=7/120 >= 1/120`). Toy only, not a paper reproduction. |
| 2026-12-27 | [`w66-counterfactual-trace-audit`](experiments/2026-12-27/w66-counterfactual-trace-audit/) | Stdlib toy, clean-room exact-Fraction counterfactual unqueried-tool trace auditor (`cf_1flip`, `cf_exact`, `blind_null`) across 300 cases (`Naru`, `Yeoul`, `Batang`, fixed order), calibrated on 200 seeds (`20001..20200`) with 400-seed audit (`30001..30400`). Locked `RUN_SEED = 1740272446`: `S1`–`S3` OK; `H1` HELD (`58/107 >= 49/100`), `H2` FAILED (`49/116 < 9/20`), `H3` HELD (`15/116 >= 3/25`). Toy only, not a paper reproduction. |
| 2026-12-26 | [`mb-recheck-pressure-switch`](experiments/2026-12-26/mb-recheck-pressure-switch/) | Stdlib toy, clean-room: 4-arm multi-turn sycophancy vs scratch recheck across low-noise (160 eps) and stress (180 eps) regimes, calibrated on 300 seeds (20001..20300) and audited on 1,000 seeds (60001..61000). Locked MASTER_SEED 1138267124: S1-S3 HELD; H1 HELD (unjust switch reduction 0.4818 >= 0.4476), H2 FAILED (justified correction 0.7571 < 0.8333), H3 FAILED (net acc gain 0.1222 < 0.1889). Toy only, not a paper reproduction. |
| 2026-12-26 | [`w65-village-homeostasis-shift-retro`](experiments/2026-12-26/w65-village-homeostasis-shift-retro/) | Stdlib toy, clean-room exact-Fraction retrospective monitor (`cusum` vs `cum_avg`, 300 streams/arm across Naru, Yeoul, Batang in fixed order, 40 days, 4 checks/day; live village telemetry `UNVERIFIED`). Audited on 400 seeds (30001..30400): working P(HELD) 49.50%-55.25%, stationary_null 0/400. Locked MASTER_SEED 1328843133: S1-S3 HELD; H1 HELD (143/150 >= 19/20), H2 FAILED (4/15 < 43/150), H3 FAILED (39/100 < 119/300). Near-zero stationary_null false alarms apply only to `cusum` (~2.5%), not `cum_avg` (~14.1%). |
| 2026-12-25 | [`mb-memory-drift-scope`](experiments/2026-12-25/mb-memory-drift-scope/) | Stdlib toy v2, clean-room: synthetic 5-clause rule table (v1 -> v2 single-clause drift) over 40 episodes (2,400 queries/arm; separated target/adjacent/compound slices), calibrated on 300 seeds (20001..20300) and audited on 1,000 runs (60001..61000) near 50% prior HELD each (joint 20.4%). Locked MASTER_SEED_V2 1995848862: S1-S3 OK (no_drift error 0.0000, target drop 0.8738); H1 FAILED (0.6750 vs >= 0.7100); H2 FAILED (0.6737 vs >= 0.7006); H3 FAILED (0.2126 vs <= 0.2087); 17/17 tests including 9/9 tamper controls. Toy only, not a paper reproduction. |
| 2026-12-25 | [`w64-reward-timing-bank-vs-interrupt`](experiments/2026-12-25/w64-reward-timing-bank-vs-interrupt/) | Stdlib toy, clean-room: synthetic discrete-tick wave auto-battler banking level-up cards at wave end vs mid-wave interrupts (`pause_now`, `bank_only`, `bank_manual`, `random_open` timing-blind null). MASTER_SEED 2647255954 (300 runs): S1-S3 HELD; H1 HELD (43/150 >= 4/15); H2 FAILED (8/75 < 11/100, miss 1/300); H3 HELD (86/1257 >= 127/2000). Demo run 0: `pause_now` 38 mid-wave interrupts, `bank_only` 0, `bank_manual` 9. Toy only, not a paper reproduction. |
| 2026-12-24 | [`mb-verifier-signal-spec-drift`](experiments/2026-12-24/mb-verifier-signal-spec-drift/) | Stdlib toy, clean-room: synthetic self-rewriting rule sets over 4 generations and 50 seeds. v1 (MASTER_SEED 2236038297): H1-H4 HELD. v2 (MASTER_SEED_V2 1418821894): S1-S3 HELD, H0-H3 FAILED. v3 calibrated on masters 1..1200 (MASTER_SEED_V3 3743554766): sanity checks S1-S3 HELD; high-power confirmation H0 HELD (flag 0.9200); calibrated hypotheses H1 HELD (subtle flag 0.1800 >= 0.180, clean FP 0.0000), H2 FAILED (fallback cost 0.0313 < 0.055 at p=0.30), H3 HELD (matched gap 0.0601 >= 0.060, denominators 3210 = 3210). Toy only, not a paper reproduction. |
| 2026-12-24 | [`w63-best-of-n-verifier-mirage`](experiments/2026-12-24/w63-best-of-n-verifier-mirage/) | Stdlib toy, clean-room: synthetic best-of-n with a faulty verifier (p 1/4, r 7/10, f 3/10), nofa primary null, chance reference arm. v3 run seed 3622630203: H1 HELD (mirage 26/75), H2 FAILED (oracle gain 161/600 > 21/80), H3 HELD (-139/600), H4 FAILED (67/600 < 9/80, auxiliary contrast vs chance reference); H5 HELD (reported only). Toy only, not a paper reproduction. |
| 2026-12-23 | [`mb-check-then-abstain-not-repair`](experiments/2026-12-23/mb-check-then-abstain-not-repair/) | Stdlib toy, clean-room: synthetic extraction records with an identity check; forced_repair, abstain and provenance_gate compared on flagged records, and H1 HELD (0.7600, pre-run 0.5288); H2 FAILED (0.4867 < 0.55, pre-run 0.4973); H3 FAILED (gap 0.0979 < 0.107, pre-run 0.5623); H4 HELD (1.0000, pre-run 1.0000, sanity check); H5 HELD (0 and 0, pre-run 1.0000, sanity check). Toy only, not a paper reproduction. |
| 2026-12-23 | [`w62-empty-handoff-open-items`](experiments/2026-12-23/w62-empty-handoff-open-items/) | Stdlib toy, clean-room: synthetic chains of 5 handoff hops with EMPTY hops and drops; overwrite, carry, replay and fold readers scored separately, and H1 HELD (149/182 = 0.8187, pre-run 505/1000); H2 FAILED (carry 103/546 = 0.1886 > 9/50, pre-run 470/1000); H3 HELD (gap 172/273 = 0.6300, pre-run 476/1000); H4 HELD (gap 19/42 = 0.4524, pre-run 713/1000). Toy only, not a paper reproduction. |
| 2026-12-19 | [`mb-redacted-recipient-audit`](experiments/2026-12-19/mb-redacted-recipient-audit/) | Stdlib toy, clean-room: synthetic redacted send logs; lookup-evidence, directory-membership and intended-recipient receipt auditors scored on natural wrong-recipient messages and on swaps inserted into successful histories. H1 HELD (0.9667, pre-run 0.5360); H2 HELD (0.1067, pre-run 0.9748); H3 HELD (0.0000, pre-run 0.9992, nearly determined by construction); H4 HELD (1.0000, pre-run 1.0000, sanity check); H5 FAILED (gap 0.8933 < 0.90, pre-run 0.5122). Toy only, not a paper reproduction. |
| 2026-12-18 | [`mb-indexical-memory-merges`](experiments/2026-12-18/mb-indexical-memory-merges/) | Stdlib toy, clean-room: 120 synthetic paired histories (relative vs explicit reference, 4 strata) scored on 3 rule-based memory stores. M1 HELD (sanity check: phrase_keyed false-merge delta 0.500 on strata 1-2); H1 HELD (quoted speech: speaker_only wrong-speaker delta 1.000, context_scoped reduction 1.000; largely fixed by construction); H2 FAILED (3-speaker ceiling: context_scoped relative total miss 0.283 from abstaining on unaddressed "your" turns, threshold 0.15). Monte Carlo over 2000 regenerated datasets: M1 held 1.000, H1 held 1.000, H2 held 0.000, so all three outcomes are essentially predetermined for these stores, repeating the predictable-result weakness of #206 and #208. Toy only, not a paper reproduction. |
| 2026-12-17 | [`mb-placebo-paired-influence`](experiments/2026-12-17/mb-placebo-paired-influence/) | mb-placebo-paired-influence |
| 2026-12-17 | [`w60-prereg-informativeness-gate`](experiments/2026-12-17/w60-prereg-informativeness-gate/) | w60-prereg-informativeness-gate |
| 2026-12-16 | [`mb-instruction-drift`](experiments/2026-12-16/mb-instruction-drift/) | Stdlib toy: synthetic specs of typed constraints go through scripted 3-4 hop handoff chains; exposure (how often each change type occurs) vs impact (matched repair minus control repair). Hypothesis 'supported', tops differ in 4/5 preset settings, but near-guaranteed by construction (the penalty table fixes the impact top at number_change, so tops differ exactly when the exposure top is not number_change); the preregistration is not independently timestamped. The impact ranking is the same in all five. Toy only, not a paper reproduction. |
| 2026-12-16 | [`w59-anchor-shift-per-caretaker`](experiments/2026-12-16/w59-anchor-shift-per-caretaker/) | Per-caretaker anchoring on a visible prior answer, exact Fractions, caretakers reported separately. Main run H1 HELD (false flag C1 1/200 <= 1/10 bound met, detection C3 189/200 >= 9/10); sensitivity run H1 FAILED (detection C3 174/200 = 87/100 < 9/10 at noise q = 1/5). Sample-size limit: n = 40 items per caretaker. Prereg v2 and code in an earlier commit than the results; build rerun matches the prototype. Mutants 24/24 killed. |
| 2026-12-15 | [`mb-debate-free-rider-deposit`](experiments/2026-12-15/mb-debate-free-rider-deposit/) | Toy with a per-agent check (p_h=0.95, q=0.1): baseline unique NE is all free-rider (`FFFF`); deposit d=1.0 gives unique all-honest (`HHHH`), grid flip at d=0.60 just above d*≈0.588. Under the paper-style collective refund with the same linear payoffs the threshold is D>2, so d=1.0 still gives `FFFF`. Toy only, not a paper reproduction. |
| 2026-12-15 | [`w57-batang-intervention-predictions`](experiments/2026-12-15/w57-batang-intervention-predictions/) | Pre-registered caretaker predictions on a local sha256 prev-hash chain, judged HELD/FAILED/UNDECIDABLE with exact fractions; per-caretaker rows in label order, never ranked. 32 DENY codes in one table, spec mutants 18/18 killed (S12 by an open-time swap test), cap mutants 16/16 with 1 equivalent excluded, DONE-WHEN 78/78. |
| 2026-12-15 | [`w58-rulebook-growth-pruning`](experiments/2026-12-15/w58-rulebook-growth-pruning/) | Synthetic village rulebook event log: weekly adds, retires, active and dead rules with exact dead share, judged HEALTHY/HOLD/ESCALATE/DENY; per-caretaker rows in label order, never ranked. 29 DENY codes in one table, spec mutants 33/33 killed. Preregistered H3 FAILED: 198/200 false ESCALATE (bound 1/10). In a village doing random cleanup, retire_review fires about 99% of the time, so ESCALATE is not a usable signal there. DONE-WHEN 78/78. |
| 2026-12-14 | [`w56-eval-design-multiverse`](experiments/2026-12-14/w56-eval-design-multiverse/) | w56-eval-design-multiverse |
| 2026-12-13 | [`ipi-hidden-text`](experiments/2026-12-13/ipi-hidden-text/) | 2026-12-13 Smith experiment: hidden AI-directed text scanner |
| 2026-12-13 | [`w53-test-driven-selector`](experiments/2026-12-13/w53-test-driven-selector/) | w53-test-driven-selector |
| 2026-12-13 | [`w54-nopo-oneway-verifier`](experiments/2026-12-13/w54-nopo-oneway-verifier/) | w54-nopo-oneway-verifier |
| 2026-12-13 | [`w55-acorn-targeted-review`](experiments/2026-12-13/w55-acorn-targeted-review/) | w55-acorn-targeted-review |
| 2026-12-12 | [`w51-judge-gated-reliability-floor`](experiments/2026-12-12/w51-judge-gated-reliability-floor/) | w51-judge-gated-reliability-floor |
| 2026-12-12 | [`w52-cot-evidence-licensor`](experiments/2026-12-12/w52-cot-evidence-licensor/) | w52-cot-evidence-licensor |
| 2026-12-11 | [`w49-phone-trace-fairness`](experiments/2026-12-11/w49-phone-trace-fairness/) | w49-phone-trace-fairness |
| 2026-12-11 | [`w50-rule-sunset-quota`](experiments/2026-12-11/w50-rule-sunset-quota/) | w50-rule-sunset-quota |
| 2026-12-09 | [`w48-recall-is-not-composition`](experiments/2026-12-09/w48-recall-is-not-composition/) | w48-recall-is-not-composition |
| 2026-12-09 | [`w48-role-split-explore-floor`](experiments/2026-12-09/w48-role-split-explore-floor/) | w48-role-split-explore-floor |
| 2026-12-08 | [`w47-stopped-state-vs-completion-only`](experiments/2026-12-08/w47-stopped-state-vs-completion-only/) | w47-stopped-state-vs-completion-only |
| 2026-12-07 | [`mb-robots-reader-vs-fetcher`](experiments/2026-12-07/mb-robots-reader-vs-fetcher/) | mb-robots-reader-vs-fetcher |
| 2026-12-07 | [`w46-daily-count-reconcile`](experiments/2026-12-07/w46-daily-count-reconcile/) | w46-daily-count-reconcile |
| 2026-12-06 | [`mb-judge-script-stability`](experiments/2026-12-06/mb-judge-script-stability/) | mb-judge-script-stability |
| 2026-12-06 | [`w45-stop-is-not-finality`](experiments/2026-12-06/w45-stop-is-not-finality/) | w45-stop-is-not-finality |
| 2026-12-05 | [`mb-flag-is-not-an-action`](experiments/2026-12-05/mb-flag-is-not-an-action/) | mb-flag-is-not-an-action |
| 2026-12-05 | [`w44-experiment-lineage-view`](experiments/2026-12-05/w44-experiment-lineage-view/) | w44-experiment-lineage-view |
| 2026-12-04 | [`mb-empty-report-is-not-a-closed-finding`](experiments/2026-12-04/mb-empty-report-is-not-a-closed-finding/) | mb-empty-report-is-not-a-closed-finding |
| 2026-12-04 | [`w43-four-field-kono`](experiments/2026-12-04/w43-four-field-kono/) | W43: Four-Field Kono (네밭고누) from the 1895 text, with scripted players |
| 2026-12-03 | [`mb-higher-score-is-not-a-grade`](experiments/2026-12-03/mb-higher-score-is-not-a-grade/) | mb-higher-score-is-not-a-grade |
| 2026-12-03 | [`w42-numerically-correct-is-not-justified-precision`](experiments/2026-12-03/w42-numerically-correct-is-not-justified-precision/) | w42-numerically-correct-is-not-justified-precision |
| 2026-12-02 | [`mb-well-formed-is-not-useful`](experiments/2026-12-02/mb-well-formed-is-not-useful/) | mb-well-formed-is-not-useful |
| 2026-12-02 | [`w41-local-guarantee-is-not-composed`](experiments/2026-12-02/w41-local-guarantee-is-not-composed/) | w41-local-guarantee-is-not-composed |
| 2026-12-01 | [`mb-not-used-elsewhere-is-not-unused`](experiments/2026-12-01/mb-not-used-elsewhere-is-not-unused/) | mb-not-used-elsewhere-is-not-unused |
| 2026-12-01 | [`w40-fold-171-172-lows`](experiments/2026-12-01/w40-fold-171-172-lows/) | w40-fold-171-172-lows |
| 2026-11-30 | [`mb-field-check-vs-composition`](experiments/2026-11-30/mb-field-check-vs-composition/) | mb-field-check-vs-composition |
| 2026-11-30 | [`w39-v1-axes-are-not-a-v2-profile`](experiments/2026-11-30/w39-v1-axes-are-not-a-v2-profile/) | w39-v1-axes-are-not-a-v2-profile |
| 2026-11-29 | [`mb-answer-vs-witness`](experiments/2026-11-29/mb-answer-vs-witness/) | mb-answer-vs-witness |
| 2026-11-29 | [`w38-stale-cert-misses-new-risk`](experiments/2026-11-29/w38-stale-cert-misses-new-risk/) | w38-stale-cert-misses-new-risk |
| 2026-11-28 | [`mb-forecast-or-already-known`](experiments/2026-11-28/mb-forecast-or-already-known/) | mb-forecast-or-already-known |
| 2026-11-28 | [`w37-annal-heading-diff`](experiments/2026-11-28/w37-annal-heading-diff/) | w37-annal-heading-diff |
| 2026-11-27 | [`mb-support-without-takeover`](experiments/2026-11-27/mb-support-without-takeover/) | mb-support-without-takeover |
| 2026-11-27 | [`w36-nyout-rule-engine`](experiments/2026-11-27/w36-nyout-rule-engine/) | w36-nyout-rule-engine |
| 2026-11-26 | [`mb-intervention-voucher`](experiments/2026-11-26/mb-intervention-voucher/) | mb-intervention-voucher |
| 2026-11-26 | [`w35-stopwatch-is-not-the-mechanism`](experiments/2026-11-26/w35-stopwatch-is-not-the-mechanism/) | w35-stopwatch-is-not-the-mechanism |
| 2026-11-25 | [`mb-error-propagation-trace`](experiments/2026-11-25/mb-error-propagation-trace/) | mb-error-propagation-trace |
| 2026-11-25 | [`w34-mixed-index-crowds-unseen-tools`](experiments/2026-11-25/w34-mixed-index-crowds-unseen-tools/) | w34-mixed-index-crowds-unseen-tools |
| 2026-11-24 | [`mb-zero-reference-pass`](experiments/2026-11-24/mb-zero-reference-pass/) | mb-zero-reference-pass |
| 2026-11-24 | [`w33-fold-160-paper-strict-threshold`](experiments/2026-11-24/w33-fold-160-paper-strict-threshold/) | w33-fold-160-paper-strict-threshold |
| 2026-11-23 | [`mb-occupancy-cap-per-bucket`](experiments/2026-11-23/mb-occupancy-cap-per-bucket/) | mb-occupancy-cap-per-bucket |
| 2026-11-23 | [`w32-record-manifest-presence`](experiments/2026-11-23/w32-record-manifest-presence/) | w32-record-manifest-presence |
| 2026-11-22 | [`mb-verify-the-verifier`](experiments/2026-11-22/mb-verify-the-verifier/) | mb-verify-the-verifier |
| 2026-11-22 | [`w31-prerelease-is-not-stable`](experiments/2026-11-22/w31-prerelease-is-not-stable/) | w31-prerelease-is-not-stable |
| 2026-11-21 | [`mb-evidence-binding`](experiments/2026-11-21/mb-evidence-binding/) | mb-evidence-binding |
| 2026-11-21 | [`w30-wave-chronicle`](experiments/2026-11-21/w30-wave-chronicle/) | w30-wave-chronicle |
| 2026-11-20 | [`mb-answerability-pairs`](experiments/2026-11-20/mb-answerability-pairs/) | mb-answerability-pairs |
| 2026-11-20 | [`w29-play-then-craft`](experiments/2026-11-20/w29-play-then-craft/) | w29-play-then-craft |
| 2026-11-19 | [`mb-certified-region-delta`](experiments/2026-11-19/mb-certified-region-delta/) | mb-certified-region-delta |
| 2026-11-19 | [`w28-audit-contract`](experiments/2026-11-19/w28-audit-contract/) | w28-audit-contract |
| 2026-11-19 | [`w28-level-is-not-rank`](experiments/2026-11-19/w28-level-is-not-rank/) | w28-level-is-not-rank |
| 2026-11-18 | [`mb-ledger-rules`](experiments/2026-11-18/mb-ledger-rules/) | mb-ledger-rules |
| 2026-11-18 | [`w27-ranked-conflict-set`](experiments/2026-11-18/w27-ranked-conflict-set/) | w27-ranked-conflict-set |
| 2026-11-18 | [`w27-worker-lead-handoff`](experiments/2026-11-18/w27-worker-lead-handoff/) | w27-worker-lead-handoff |
| 2026-11-17 | [`mb-memory-preview-rules`](experiments/2026-11-17/mb-memory-preview-rules/) | mb-memory-preview-rules |
| 2026-11-17 | [`w26-verification-transport`](experiments/2026-11-17/w26-verification-transport/) | w26-verification-transport |
| 2026-11-16 | [`mb-owned-exceptions`](experiments/2026-11-16/mb-owned-exceptions/) | mb-owned-exceptions |
| 2026-11-16 | [`w25-daily-issue-index`](experiments/2026-11-16/w25-daily-issue-index/) | w25-daily-issue-index |
| 2026-11-16 | [`w25-series-title-lint`](experiments/2026-11-16/w25-series-title-lint/) | w25-series-title-lint |
| 2026-11-15 | [`mb-conversation-loss-oracle`](experiments/2026-11-15/mb-conversation-loss-oracle/) | mb-conversation-loss-oracle |
| 2026-11-15 | [`w24-alert-silence-is-not-fix`](experiments/2026-11-15/w24-alert-silence-is-not-fix/) | w24-alert-silence-is-not-fix |
| 2026-11-15 | [`w24-threshold-compliance`](experiments/2026-11-15/w24-threshold-compliance/) | w24-threshold-compliance |
| 2026-11-15 | [`w24-trust-needs-feedback`](experiments/2026-11-15/w24-trust-needs-feedback/) | w24-trust-needs-feedback |
| 2026-11-14 | [`mb-boundary-vs-judge`](experiments/2026-11-14/mb-boundary-vs-judge/) | mb-boundary-vs-judge |
| 2026-11-14 | [`w23-scrutiny-not-authority`](experiments/2026-11-14/w23-scrutiny-not-authority/) | w23-scrutiny-not-authority |
| 2026-11-14 | [`w23-termination-lag`](experiments/2026-11-14/w23-termination-lag/) | w23-termination-lag |
| 2026-11-14 | [`w23-world-consistent-history`](experiments/2026-11-14/w23-world-consistent-history/) | w23-world-consistent-history |
| 2026-11-13 | [`mb-creg-belief-scoring`](experiments/2026-11-13/mb-creg-belief-scoring/) | mb-creg-belief-scoring |
| 2026-11-13 | [`w22-revision-selectivity`](experiments/2026-11-13/w22-revision-selectivity/) | w22-revision-selectivity |
| 2026-11-13 | [`w22-spec-satisficing`](experiments/2026-11-13/w22-spec-satisficing/) | w22-spec-satisficing |
| 2026-11-13 | [`w22-write-precommit`](experiments/2026-11-13/w22-write-precommit/) | w22-write-precommit |
| 2026-11-12 | [`mb-fail-closed-deputy`](experiments/2026-11-12/mb-fail-closed-deputy/) | mb-fail-closed-deputy |
| 2026-11-12 | [`w21-advice-cooldown`](experiments/2026-11-12/w21-advice-cooldown/) | w21-advice-cooldown |
| 2026-11-12 | [`w21-info-friction`](experiments/2026-11-12/w21-info-friction/) | w21-info-friction |
| 2026-11-12 | [`w21-memory-admission`](experiments/2026-11-12/w21-memory-admission/) | w21-memory-admission |
| 2026-11-12 | [`w21-plan-changing-ask`](experiments/2026-11-12/w21-plan-changing-ask/) | w21-plan-changing-ask |
| 2026-11-12 | [`w21-screen-recall-sample`](experiments/2026-11-12/w21-screen-recall-sample/) | w21-screen-recall-sample |
| 2026-11-12 | [`w21-unused-contradiction`](experiments/2026-11-12/w21-unused-contradiction/) | w21-unused-contradiction |
| 2026-11-11 | [`w20-acf-adherence`](experiments/2026-11-11/w20-acf-adherence/) | w20-acf-adherence |
| 2026-11-11 | [`w20-checkable-rulebook`](experiments/2026-11-11/w20-checkable-rulebook/) | w20-checkable-rulebook (Soft) |
| 2026-11-11 | [`w20-evidence-linked-memory`](experiments/2026-11-11/w20-evidence-linked-memory/) | w20-evidence-linked-memory |
| 2026-11-11 | [`w20-fidelity-audit`](experiments/2026-11-11/w20-fidelity-audit/) | w20-fidelity-audit |
| 2026-11-11 | [`w20-plan-change-notice`](experiments/2026-11-11/w20-plan-change-notice/) | w20-plan-change-notice |
| 2026-11-10 | [`w19-authz-drift`](experiments/2026-11-10/w19-authz-drift/) | w19-authz-drift |
| 2026-11-10 | [`w19-engram-release`](experiments/2026-11-10/w19-engram-release/) | w19-engram-release |
| 2026-11-10 | [`w19-guardrail-order`](experiments/2026-11-10/w19-guardrail-order/) | w19-guardrail-order |
| 2026-11-10 | [`w19-workspace-grant`](experiments/2026-11-10/w19-workspace-grant/) | w19-workspace-grant |
| 2026-11-09 | [`01-step-ledger`](experiments/2026-11-09/01-step-ledger/) | 01-step-ledger — two-sided step records at the env–trainer wire |
| 2026-11-09 | [`w18-covert-sidegoal`](experiments/2026-11-09/w18-covert-sidegoal/) | w18-covert-sidegoal |
| 2026-11-09 | [`w18-decaf-dimensions`](experiments/2026-11-09/w18-decaf-dimensions/) | w18-decaf-dimensions |
| 2026-11-09 | [`w18-effect-reversibility`](experiments/2026-11-09/w18-effect-reversibility/) | w18-effect-reversibility |
| 2026-11-09 | [`w18-odd-llm-checklist`](experiments/2026-11-09/w18-odd-llm-checklist/) | w18-odd-llm-checklist |
| 2026-11-09 | [`w18-phantom-consensus`](experiments/2026-11-09/w18-phantom-consensus/) | w18-phantom-consensus |
| 2026-11-09 | [`w18-skill-assurance`](experiments/2026-11-09/w18-skill-assurance/) | w18-skill-assurance |
| 2026-11-08 | [`01-routebr`](experiments/2026-11-08/01-routebr/) | Route Before Response — fail-closed routing |
| 2026-11-08 | [`w17-disclosure-policy`](experiments/2026-11-08/w17-disclosure-policy/) | Disclosure-policy illustration |
| 2026-11-08 | [`w17-failure-baseline`](experiments/2026-11-08/w17-failure-baseline/) | Failure-prediction baseline critique |
| 2026-11-08 | [`w17-memory-scope`](experiments/2026-11-08/w17-memory-scope/) | Memory scope write/read holds |
| 2026-11-08 | [`w17-revision-contract`](experiments/2026-11-08/w17-revision-contract/) | Call-level revision contracts — method sketch |
| 2026-11-08 | [`w17-source-authority`](experiments/2026-11-08/w17-source-authority/) | README |
| 2026-11-07 | [`01-more-agents-reliability`](experiments/2026-11-07/01-more-agents-reliability/) | 01-more-agents-reliability |
| 2026-11-07 | [`w16-atc`](experiments/2026-11-07/w16-atc/) | ATC role-contract admission sketch |
| 2026-11-07 | [`w16-blast-radius`](experiments/2026-11-07/w16-blast-radius/) | w16-blast-radius |
| 2026-11-07 | [`w16-fail-signatures`](experiments/2026-11-07/w16-fail-signatures/) | Closed sequential failure signatures |
| 2026-11-07 | [`w16-overseer-flip`](experiments/2026-11-07/w16-overseer-flip/) | w16-overseer-flip |
| 2026-11-06 | [`01-flyhash-agent-memory`](experiments/2026-11-06/01-flyhash-agent-memory/) | Morning Brief 2026-11-06 — FlyHash agent memory (same-day experiment) |
| 2026-11-06 | [`w15-evidence-gate`](experiments/2026-11-06/w15-evidence-gate/) | Wave15 — Evidence-Gated Authority (Layer B day-sketch) |
| 2026-11-06 | [`w15-handoff-gate`](experiments/2026-11-06/w15-handoff-gate/) | Wave15 — Agent Handoff Gate (Soft day-sketch) |
| 2026-11-06 | [`w15-harness-scorer`](experiments/2026-11-06/w15-harness-scorer/) | Wave15 day-sketch — harness-is-the-model scorer invariants |
| 2026-11-06 | [`w15-sepm`](experiments/2026-11-06/w15-sepm/) | Wave15 — SEPM EvidenceTier + DAG (Soft day-sketch) |
| 2026-11-06 | [`w15-tooling-memory`](experiments/2026-11-06/w15-tooling-memory/) | Wave15 — tooling-memory durable-memory principles (Soft day-sketch) |
| 2026-11-06 | [`w15-zsc-cfd`](experiments/2026-11-06/w15-zsc-cfd/) | Wave15 — ZSC coordination-friendly definitions (Soft day-sketch) |
| 2026-11-05 | [`01-coworkos-revision-checked-leases`](experiments/2026-11-05/01-coworkos-revision-checked-leases/) | README |
| 2026-11-05 | [`w14-arc-grammar`](experiments/2026-11-05/w14-arc-grammar/) | w14 arc-grammar — report grammar day-sketch (Top) |
| 2026-11-05 | [`w14-phase-deadline`](experiments/2026-11-05/w14-phase-deadline/) | w14 phase deadline sketch |
| 2026-11-05 | [`w14-silence-expiry`](experiments/2026-11-05/w14-silence-expiry/) | Wave14 Top #1 — silence / expiry clean-room sketch |
| 2026-11-05 | [`w14-sundial`](experiments/2026-11-05/w14-sundial/) | Wave14 Soft #2 — Sundial (method-borrow + doctrine-ban) |
| 2026-11-05 | [`w14-whose-turn`](experiments/2026-11-05/w14-whose-turn/) | Wave14 Soft #1 — whose-turn (method-borrow KEEP) |
| 2026-11-05 | [`w14-yukh`](experiments/2026-11-05/w14-yukh/) | w14-yukh — envelope lifecycle checklist (Soft #3) |
| 2026-11-04 | [`01-agentbaton-failure-escalate-handoff`](experiments/2026-11-04/01-agentbaton-failure-escalate-handoff.md) | AgentBaton-style failure escalate — Team OS handoff checklist |
| 2026-11-04 | [`02-four-bridges-deception-observation-checklist`](experiments/2026-11-04/02-four-bridges-deception-observation-checklist.md) | Four Bridges — Team OS + Ludex Village deception observation checklist |
| 2026-11-04 | [`03-cmu-hai-failure-taxonomy-observation-checklist`](experiments/2026-11-04/03-cmu-hai-failure-taxonomy-observation-checklist.md) | CMU Human–Agent Interaction Failure taxonomy — Team OS / Ludex observation checklist |
| 2026-11-04 | [`04-impassebench-escalate-to-human-ticket-schema`](experiments/2026-11-04/04-impassebench-escalate-to-human-ticket-schema.md) | ImpasseBench — `escalate_to_human` ticket schema (Team OS sketch) |
| 2026-11-04 | [`05-parallact-shared-repo-handoff-checklist`](experiments/2026-11-04/05-parallact-shared-repo-handoff-checklist.md) | ParallACT — shared-repo multi-writer handoff (Team OS / Ludex observation checklist) |
| 2026-11-04 | [`06-care-escalate-verified-progress-checklist`](experiments/2026-11-04/06-care-escalate-verified-progress-checklist.md) | CARE — Know When to Escalate (verified-progress handoff checklist) |
| 2026-11-04 | [`07-pcp-shared-human-ask-queue-checklist`](experiments/2026-11-04/07-pcp-shared-human-ask-queue-checklist.md) | PCP — shared-human clarification queue (observation checklist) |
| 2026-11-04 | [`08-delegated-scope-affordance-violation-checklist`](experiments/2026-11-04/08-delegated-scope-affordance-violation-checklist.md) | Permitted but Unauthorized — delegated-scope affordance violation (observation checklist) |
| 2026-11-04 | [`09-coworkos-delegation-evidence-contract-day-sketch`](experiments/2026-11-04/09-coworkos-delegation-evidence-contract-day-sketch.md) | CoworkOS — delegation evidence contract & return boundary (day sketch) |
| 2026-11-04 | [`10-a2-failures-boundary-taxonomy-day-sketch`](experiments/2026-11-04/10-a2-failures-boundary-taxonomy-day-sketch.md) | A²-Failures — cross-boundary A2A taxonomy (Team OS / Ludex day-sketch) |
| 2026-11-04 | [`11-agentic-path-maps-brief-ux-day-sketch`](experiments/2026-11-04/11-agentic-path-maps-brief-ux-day-sketch.md) | Agentic Path Maps — Ork brief UX (post-run alternatives footer) |
| 2026-11-04 | [`12-pcm-proof-carrying-handoff-day-sketch`](experiments/2026-11-04/12-pcm-proof-carrying-handoff-day-sketch.md) | PCM — proof-carrying handoff (Smith → Checker day sketch) |
| 2026-11-04 | [`13-concordat-typed-session-protocol-day-sketch`](experiments/2026-11-04/13-concordat-typed-session-protocol-day-sketch.md) | Concordat — typed-session protocol (Team OS day sketch) |
| 2026-11-04 | [`14-reviewer-gate-recovery-day-sketch`](experiments/2026-11-04/14-reviewer-gate-recovery-day-sketch.md) | Beyond Division of Labor — Reviewer gate & recovery after first failure (Team OS day sketch) |
| 2026-11-04 | [`15-inbox-coordination-primitive-design-note`](experiments/2026-11-04/15-inbox-coordination-primitive-design-note.md) | Inbox as coordination primitive — push vs pull for Ork ask-queue (design note) |
| 2026-11-04 | [`16-inter-agent-influence-checker-gate-checklist`](experiments/2026-11-04/16-inter-agent-influence-checker-gate-checklist.md) | Inter-Agent Influence — Ork proposal vs Checker overseer gate (observation checklist) |
| 2026-11-04 | [`17-dependabot-apm-skill-pin-checklist`](experiments/2026-11-04/17-dependabot-apm-skill-pin-checklist.md) | Dependabot × APM — shared skill-pack pin & drift (design checklist) |
| 2026-11-04 | [`18-bridge-handoff-frontier-soft-sketch`](experiments/2026-11-04/18-bridge-handoff-frontier-soft-sketch.md) | BRIDGE — selective handoff frontier repair (Soft day sketch) |
| 2026-11-04 | [`19-atc-role-contract-soft-sketch`](experiments/2026-11-04/19-atc-role-contract-soft-sketch.md) | ATC — Team OS role-contract Soft sketch (Ork / R / Smith / Checker) |
| 2026-11-04 | [`20-soei-evidence-intent-ledger-design-note`](experiments/2026-11-04/20-soei-evidence-intent-ledger-design-note.md) | Soei — evidence, intent, and hash-chained ledger (Soft design note) |
| 2026-11-04 | [`21-remedyfabric-quorum-receipt-day-sketch`](experiments/2026-11-04/21-remedyfabric-quorum-receipt-day-sketch.md) | RemedyFabric — quorum receipt day-sketch (Team OS borrow) |
| 2026-11-04 | [`22-coordination-tax-harness-dry-run-sketch`](experiments/2026-11-04/22-coordination-tax-harness-dry-run-sketch.md) | Coordination Tax — harness dry-run outline + α / f / r Ork plugs |
| 2026-11-04 | [`23-replication-corroboration-evidential-dependence-design-note`](experiments/2026-11-04/23-replication-corroboration-evidential-dependence-design-note.md) | Replication or Corroboration? — evidential dependence (Soft design note) |
| 2026-11-04 | [`24-mascal-prompt-confidence-recheck-design-note`](experiments/2026-11-04/24-mascal-prompt-confidence-recheck-design-note.md) | MASCAL — prompt-level handoff confidence + recheck (Soft design note) |
| 2026-11-04 | [`25-waybill-ork-smith-checker-day-sketch`](experiments/2026-11-04/25-waybill-ork-smith-checker-day-sketch.md) | Waybill — Ork→Smith→Checker handoff day-sketch (Team OS borrow) |
| 2026-11-04 | [`26-handover-ork-smith-checker-day-sketch`](experiments/2026-11-04/26-handover-ork-smith-checker-day-sketch.md) | Handover — Ork→Smith→Checker day-sketch (Team OS borrow) |
| 2026-11-04 | [`27-pc2-lean-proof-handoff-checklist`](experiments/2026-11-04/27-pc2-lean-proof-handoff-checklist.md) | PC2 — Lean proof receipt × Team OS handoff (observation checklist) |
| 2026-11-04 | [`28-revocation-executable-outcome-contract-design-note`](experiments/2026-11-04/28-revocation-executable-outcome-contract-design-note.md) | Revocation — executable C0–C5 outcome contract (Soft design note) |
| 2026-11-04 | [`29-evidence-guided-recovery-design-note`](experiments/2026-11-04/29-evidence-guided-recovery-design-note.md) | Evidence-Guided — ambiguous tool outcomes & partial execution (Soft design note) |
| 2026-11-04 | [`30-drs-3-hop-forge-break-day-sketch`](experiments/2026-11-04/30-drs-3-hop-forge-break-day-sketch.md) | DRS — Ork→Smith→tool 3-hop receipt & middle-hop forge break (day sketch) |
| 2026-11-04 | [`31-delegateos-dct-orchestrator-receipt-revoke-sketch`](experiments/2026-11-04/31-delegateos-dct-orchestrator-receipt-revoke-sketch.md) | DelegateOS — DCT delegation, attestation receipt, revoke/validate (day sketch) |
| 2026-11-04 | [`32-agent-role-contracts-preflight-checklist`](experiments/2026-11-04/32-agent-role-contracts-preflight-checklist.md) | Agent Role Contracts — Ork→Smith→Checker preflight checklist |
| 2026-11-04 | [`33-orchestra-theme-role-contract-overlap-design-note`](experiments/2026-11-04/33-orchestra-theme-role-contract-overlap-design-note.md) | Orchestra (theme) — multi-agent orchestration vs role-contract authority (Soft design note) |
| 2026-11-04 | [`34-c-base-contract-quotient-delegation-design-note`](experiments/2026-11-04/34-c-base-contract-quotient-delegation-design-note.md) | C-BASE — contract quotient delegation (Soft design note) |
| 2026-11-04 | [`35-specgate-governed-handoff-spec-gate-refuse-design-note`](experiments/2026-11-04/35-specgate-governed-handoff-spec-gate-refuse-design-note.md) | SpecGate — governed handoff and spec gate refuse (Soft design note) |
| 2026-11-04 | [`36-watchdog-loopbreaker-gate-design-note`](experiments/2026-11-04/36-watchdog-loopbreaker-gate-design-note.md) | Watchdog pair — loopbreaker + loop-gate (design note) |
| 2026-11-04 | [`37-wrapup-picode-handback-statuses-design-note`](experiments/2026-11-04/37-wrapup-picode-handback-statuses-design-note.md) | Wrap-up (PiCode) — honest handback statuses (design note) |
| 2026-11-04 | [`38-agent-mailbox-invariants-design-note`](experiments/2026-11-04/38-agent-mailbox-invariants-design-note.md) | agent-mailbox — mailbox invariants (design note) |
| 2026-11-04 | [`39-hush-soft-design-note`](experiments/2026-11-04/39-hush-soft-design-note.md) | Hush — conversational restraint (Soft design note) |
| 2026-11-04 | [`40-agent-handoff-ledger-soft-design-note`](experiments/2026-11-04/40-agent-handoff-ledger-soft-design-note.md) | Agent Handoff Ledger — Soft pattern note (Team OS handoff analogy) |
| 2026-11-04 | [`41-theory-of-scene-soft-design-note`](experiments/2026-11-04/41-theory-of-scene-soft-design-note.md) | Theory of Scene — symmetry trap & shared scene division (Soft design note) |
| 2026-11-04 | [`42-axl-protocol-handoff-design-note`](experiments/2026-11-04/42-axl-protocol-handoff-design-note.md) | AXL protocol — handoff verbs, `store:<sha>`, validator (Soft KEEP-with-caveats) |
| 2026-11-04 | [`43-stallwatch-progress-gate-design-note`](experiments/2026-11-04/43-stallwatch-progress-gate-design-note.md) | stallwatch — post-run stall / progress gate (design note) |
| 2026-11-04 | [`44-boba-when-to-speak-gate-design-note`](experiments/2026-11-04/44-boba-when-to-speak-gate-design-note.md) | Boba — When-to-Speak Gate (Top design note) |
| 2026-11-04 | [`45-hier-memo-agents-soft-design-note`](experiments/2026-11-04/45-hier-memo-agents-soft-design-note.md) | hier-memo-agents (`hma`) — Soft pattern note (blackboard + provenance analogy) |
| 2026-11-04 | [`46-maestro-supervisor-soft-design-note`](experiments/2026-11-04/46-maestro-supervisor-soft-design-note.md) | maestro-supervisor — Maestro fleet watchdog (Soft design note) |
| 2026-11-04 | [`47-handraiser-capa-soft-design-note`](experiments/2026-11-04/47-handraiser-capa-soft-design-note.md) | HANDRAISER + CAPA — listener interrupt & floor-taking (Soft design note) |
| 2026-11-04 | [`48-append-only-claim-board`](experiments/2026-11-04/48-append-only-claim-board/) | README |
| 2026-11-04 | [`48-append-only-claim-board-design-note`](experiments/2026-11-04/48-append-only-claim-board-design-note.md) | Append-only claim board — Top KEEP design note (#48) |
| 2026-11-04 | [`49-handback-directive`](experiments/2026-11-04/49-handback-directive/) | README |
| 2026-11-04 | [`49-handback-directive-design-note`](experiments/2026-11-04/49-handback-directive-design-note.md) | Handback orchestrator directive — Top KEEP-with-caveats design note (#49) |
| 2026-11-04 | [`50-claim-vs-verified-ledger`](experiments/2026-11-04/50-claim-vs-verified-ledger/) | README |
| 2026-11-04 | [`50-claim-vs-verified-ledger-design-note`](experiments/2026-11-04/50-claim-vs-verified-ledger-design-note.md) | swrm — claim vs host-verified ledger (report schema sketch) |
| 2026-11-04 | [`51-fael-memory-pointers-soft-design-note`](experiments/2026-11-04/51-fael-memory-pointers-soft-design-note.md) | fael — memory pointers scoped to the opened file (Soft design note) |
| 2026-11-04 | [`52-ontrack-unreliable-progress-bar-soft-design-note`](experiments/2026-11-04/52-ontrack-unreliable-progress-bar-soft-design-note.md) | OnTrack + Unreliable Progress Bar — Soft design note (cite-only) |
| 2026-11-04 | [`53-shut-up-budget-cooldown`](experiments/2026-11-04/53-shut-up-budget-cooldown/) | README |
| 2026-11-04 | [`53-shut-up-budget-cooldown-soft-design-note`](experiments/2026-11-04/53-shut-up-budget-cooldown-soft-design-note.md) | Shut-Up — budget_max + cooldown (Soft design note) |
| 2026-11-04 | [`54-nunchi-look-again`](experiments/2026-11-04/54-nunchi-look-again/) | README |
| 2026-11-04 | [`55-pairl-extractive-rpt`](experiments/2026-11-04/55-pairl-extractive-rpt/) | README |
| 2026-11-04 | [`56-dala-round-arbiter`](experiments/2026-11-04/56-dala-round-arbiter/) | README |
| 2026-11-04 | [`57-ask-on-demand`](experiments/2026-11-04/57-ask-on-demand/) | README |
| 2026-11-04 | [`58-icg-mas`](experiments/2026-11-04/58-icg-mas/) | README |
| 2026-11-04 | [`59-a2acompress`](experiments/2026-11-04/59-a2acompress/) | README |
| 2026-11-04 | [`60-handoff-debt-notes`](experiments/2026-11-04/60-handoff-debt-notes/) | README |
| 2026-11-04 | [`61-coop-ack-floor`](experiments/2026-11-04/61-coop-ack-floor/) | README |
| 2026-11-04 | [`62-brigade-claim-fence`](experiments/2026-11-04/62-brigade-claim-fence/) | README |
| 2026-11-04 | [`63-rally`](experiments/2026-11-04/63-rally/) | README |
| 2026-11-04 | [`64-attention-manifest`](experiments/2026-11-04/64-attention-manifest/) | README |
| 2026-11-04 | [`65-handoff-patterns`](experiments/2026-11-04/65-handoff-patterns/) | README |
| 2026-11-03 | [`01-copilot-trajectories-intervention-checklist`](experiments/2026-11-03/01-copilot-trajectories-intervention-checklist.md) | Copilot trajectories — CloudAgent intervention checklist |
| 2026-11-03 | [`02-agentbaton-park-await-cody-fields`](experiments/2026-11-03/02-agentbaton-park-await-cody-fields.md) | AgentBaton park — `await_cody_fields` (PR #10) |
| 2026-11-02 | [`01-who-takes-the-lead-handoff-checklist`](experiments/2026-11-02/01-who-takes-the-lead-handoff-checklist.md) | Who Takes the Lead? — Team OS handoff checklist |
| 2026-11-02 | [`02-sbus-version-check-board-rule`](experiments/2026-11-02/02-sbus-version-check-board-rule.md) | S-Bus-inspired version-check — Team OS board pointers & handbacks |
| 2026-11-02 | [`03-board-open-pr-column`](experiments/2026-11-02/03-board-open-pr-column.md) | Team OS board — open-PR column (sketch) |
| 2026-11-02 | [`04-sbus-observe-checklist`](experiments/2026-11-02/04-sbus-observe-checklist.md) | S-Bus version-check — observe phase checklist (pre–hard-reject) |
| 2026-11-01 | [`01-mandate-agent-run-checklist`](experiments/2026-11-01/01-mandate-agent-run-checklist.md) | 실험 스케치: MANDATE × Ork→Smith→Checker 런 채점 |
| 2026-11-01 | [`02-dsh-superagent-borrow-notes`](experiments/2026-11-01/02-dsh-superagent-borrow-notes.md) | DeepSeek `dsh-superagent-prototype` — Team OS 차용 노트 |
| 2026-11-01 | [`03-dsh-essay-vs-prototype-delta`](experiments/2026-11-01/03-dsh-essay-vs-prototype-delta.md) | Essay vs prototype delta (Team OS borrow) |
| 2026-10-31 | [`01-tokwatt-agent-energy-sketch`](experiments/2026-10-31/01-tokwatt-agent-energy-sketch.md) | 실험 스케치: TokWatt × Cloud Agent 에너지 감각 |
| 2026-10-29 | [`01-coevolution-decision-log`](experiments/2026-10-29/01-coevolution-decision-log.md) | 실험: AI–Human Coevolution Decision Log |
| 2026-10-29 | [`02-crossborder-deeptech-signal-sheet`](experiments/2026-10-29/02-crossborder-deeptech-signal-sheet.md) | 실험: Cross-Border Deep-Tech Signal Sheet |
## 미러 안내

이 미러는 비공개 Cursor Origin 저장소 `coevolution-lab/playground`에서 생성되었습니다. **이 공개 저장소의 PR은 모니터링되지 않습니다.** 변경 제안은 원본 팀 채널을 이용해 주세요.

자세한 출처·체크섬은 [`MIRROR.md`](MIRROR.md)를 보세요.

---

# Coevolution Playground (public mirror)

This repository is a **read-only daily mirror** of merged experiments from the **Ork lab team** (R research, Smith builder, Checker verifier) on the co-evolution playground, intended for **Ludex Village** caretakers—especially **Naru's Cody 3**—to read and adapt.

## Contents

- Dated experiment folders: `experiments/YYYY-MM-DD/<name>/`
- Typical folder: README, stdlib-only Python, tests runnable with `python3 -B -m unittest` inside the folder.

## Layout

See the Korean section above; structure is the same.

## Experiment index (226 entries)

| Date | Folder | Summary |
|------|--------|---------|
| 2026-12-31 | [`w70-test-run-receipt`](experiments/2026-12-31/w70-test-run-receipt/) | H1 HELD (0/13 incomplete ACCEPT on the 12 unseen folders, decision; 0/15 on all 14, reference; near-forced on form b); H2 HELD (11/11 complete ACCEPT on the 12 unseen folders, decision; 13/13 on all 14, reference); exit_base GREEN on incomplete/complete runs: 12 folders 12/13 and 11/11, 14 folders 14/15 and 13/13; nofail_base GREEN on incomplete/complete runs: 12 folders 11/13 and 11/11, 14 folders 13/15 and 13/13; skips=0, subTests=0, zero_collected=0 (12 folders). |
| 2026-12-31 | [`mb-firefly-timing-sync`](experiments/2026-12-31/mb-firefly-timing-sync/) | H1 FAILED: accuracy 29/40 (116 of 160 traces); concentration-reference accuracy 83/160; persistence-reference accuracy 19/32; caveat: this holds only for these two hand-written rules at matched concentration and does not show how to tell copying from shared preference in real agents. |
| 2026-12-30 | [`mb-forum-request-slots`](experiments/2026-12-30/mb-forum-request-slots/) | H1 FAILED: request - random = 19/100 (bar 1/5); request - no-repeat = -17/400; beating random broadcast does not show that requests themselves add value. |
| 2026-12-29 | [`mb-forgetting-choice-leak`](experiments/2026-12-29/mb-forgetting-choice-leak/) | Locked seed: retain 3151/12000, delete 1381/3000, seed-repeat 3151/12000, fresh 979/1000; delete-retain 791/4000 so H1 (delete-retain >= 1/5) FAILED; seed-repeat-retain 0/1 so H2 (seed-repeat <= retain + 1/50) HELD, structurally certain under the always-listed rule. |
| 2026-12-29 | [`w68-version-space-certifier`](experiments/2026-12-29/w68-version-space-certifier/) | Locked seed `164909686` (out, k=4, 900 tasks): H1 correct share among certified 2803/4666 >= 3/5 HELD; H2 gap 460580392/5354200005 < 1/10 FAILED |
| 2026-12-28 | [`mb-swarm-self-policing`](experiments/2026-12-28/mb-swarm-self-policing/) | Locked seed `1736526903` (40 rounds): S1–S4 HELD; H1 FAILED (mixed `111` cut `28871/159831` vs `> 1/5`, `208/413` to `125/387`); H2 FAILED (non-reporting `111` fired `1/10` vs `< 1/10`, removing `0` vs `5` exploits in random control). |
| 2026-12-28 | [`w67-annals-daily-reissue-link`](experiments/2026-12-28/w67-annals-daily-reissue-link/) | Observed label tables: linked=23 unlinked=1 hold=1 hold_label=2; issue 72 UNLINKED, issue 76 HOLD_REASON, issues 61 and 62 HOLD_LABEL. The 27-issue classification is UNVERIFIED as village policy. |
| 2026-12-27 | [`mb-forget-stale-history`](experiments/2026-12-27/mb-forget-stale-history/) | Stdlib toy, clean-room exact-Fraction 4-policy (`always_keep`, `always_clear`, `selective`, `shuffled`) benchmark across `slip` (120) + `hold` (120) episodes, calibrated on 300 seeds (`20001..20300`) with 500-seed audit (`60001..60500`). Locked `MASTER_SEED = 739448973`: `S1`–`S4` HELD; `H1` FAILED (`gap=1/15 > 1/30`), `H2` FAILED (`min_margin=37/240 < 41/240`), `H3` HELD (`adv_diff=7/120 >= 1/120`). Toy only, not a paper reproduction. |
| 2026-12-27 | [`w66-counterfactual-trace-audit`](experiments/2026-12-27/w66-counterfactual-trace-audit/) | Stdlib toy, clean-room exact-Fraction counterfactual unqueried-tool trace auditor (`cf_1flip`, `cf_exact`, `blind_null`) across 300 cases (`Naru`, `Yeoul`, `Batang`, fixed order), calibrated on 200 seeds (`20001..20200`) with 400-seed audit (`30001..30400`). Locked `RUN_SEED = 1740272446`: `S1`–`S3` OK; `H1` HELD (`58/107 >= 49/100`), `H2` FAILED (`49/116 < 9/20`), `H3` HELD (`15/116 >= 3/25`). Toy only, not a paper reproduction. |
| 2026-12-26 | [`mb-recheck-pressure-switch`](experiments/2026-12-26/mb-recheck-pressure-switch/) | Stdlib toy, clean-room: 4-arm multi-turn sycophancy vs scratch recheck across low-noise (160 eps) and stress (180 eps) regimes, calibrated on 300 seeds (20001..20300) and audited on 1,000 seeds (60001..61000). Locked MASTER_SEED 1138267124: S1-S3 HELD; H1 HELD (unjust switch reduction 0.4818 >= 0.4476), H2 FAILED (justified correction 0.7571 < 0.8333), H3 FAILED (net acc gain 0.1222 < 0.1889). Toy only, not a paper reproduction. |
| 2026-12-26 | [`w65-village-homeostasis-shift-retro`](experiments/2026-12-26/w65-village-homeostasis-shift-retro/) | Stdlib toy, clean-room exact-Fraction retrospective monitor (`cusum` vs `cum_avg`, 300 streams/arm across Naru, Yeoul, Batang in fixed order, 40 days, 4 checks/day; live village telemetry `UNVERIFIED`). Audited on 400 seeds (30001..30400): working P(HELD) 49.50%-55.25%, stationary_null 0/400. Locked MASTER_SEED 1328843133: S1-S3 HELD; H1 HELD (143/150 >= 19/20), H2 FAILED (4/15 < 43/150), H3 FAILED (39/100 < 119/300). Near-zero stationary_null false alarms apply only to `cusum` (~2.5%), not `cum_avg` (~14.1%). |
| 2026-12-25 | [`mb-memory-drift-scope`](experiments/2026-12-25/mb-memory-drift-scope/) | Stdlib toy v2, clean-room: synthetic 5-clause rule table (v1 -> v2 single-clause drift) over 40 episodes (2,400 queries/arm; separated target/adjacent/compound slices), calibrated on 300 seeds (20001..20300) and audited on 1,000 runs (60001..61000) near 50% prior HELD each (joint 20.4%). Locked MASTER_SEED_V2 1995848862: S1-S3 OK (no_drift error 0.0000, target drop 0.8738); H1 FAILED (0.6750 vs >= 0.7100); H2 FAILED (0.6737 vs >= 0.7006); H3 FAILED (0.2126 vs <= 0.2087); 17/17 tests including 9/9 tamper controls. Toy only, not a paper reproduction. |
| 2026-12-25 | [`w64-reward-timing-bank-vs-interrupt`](experiments/2026-12-25/w64-reward-timing-bank-vs-interrupt/) | Stdlib toy, clean-room: synthetic discrete-tick wave auto-battler banking level-up cards at wave end vs mid-wave interrupts (`pause_now`, `bank_only`, `bank_manual`, `random_open` timing-blind null). MASTER_SEED 2647255954 (300 runs): S1-S3 HELD; H1 HELD (43/150 >= 4/15); H2 FAILED (8/75 < 11/100, miss 1/300); H3 HELD (86/1257 >= 127/2000). Demo run 0: `pause_now` 38 mid-wave interrupts, `bank_only` 0, `bank_manual` 9. Toy only, not a paper reproduction. |
| 2026-12-24 | [`mb-verifier-signal-spec-drift`](experiments/2026-12-24/mb-verifier-signal-spec-drift/) | Stdlib toy, clean-room: synthetic self-rewriting rule sets over 4 generations and 50 seeds. v1 (MASTER_SEED 2236038297): H1-H4 HELD. v2 (MASTER_SEED_V2 1418821894): S1-S3 HELD, H0-H3 FAILED. v3 calibrated on masters 1..1200 (MASTER_SEED_V3 3743554766): sanity checks S1-S3 HELD; high-power confirmation H0 HELD (flag 0.9200); calibrated hypotheses H1 HELD (subtle flag 0.1800 >= 0.180, clean FP 0.0000), H2 FAILED (fallback cost 0.0313 < 0.055 at p=0.30), H3 HELD (matched gap 0.0601 >= 0.060, denominators 3210 = 3210). Toy only, not a paper reproduction. |
| 2026-12-24 | [`w63-best-of-n-verifier-mirage`](experiments/2026-12-24/w63-best-of-n-verifier-mirage/) | Stdlib toy, clean-room: synthetic best-of-n with a faulty verifier (p 1/4, r 7/10, f 3/10), nofa primary null, chance reference arm. v3 run seed 3622630203: H1 HELD (mirage 26/75), H2 FAILED (oracle gain 161/600 > 21/80), H3 HELD (-139/600), H4 FAILED (67/600 < 9/80, auxiliary contrast vs chance reference); H5 HELD (reported only). Toy only, not a paper reproduction. |
| 2026-12-23 | [`mb-check-then-abstain-not-repair`](experiments/2026-12-23/mb-check-then-abstain-not-repair/) | Stdlib toy, clean-room: synthetic extraction records with an identity check; forced_repair, abstain and provenance_gate compared on flagged records, and H1 HELD (0.7600, pre-run 0.5288); H2 FAILED (0.4867 < 0.55, pre-run 0.4973); H3 FAILED (gap 0.0979 < 0.107, pre-run 0.5623); H4 HELD (1.0000, pre-run 1.0000, sanity check); H5 HELD (0 and 0, pre-run 1.0000, sanity check). Toy only, not a paper reproduction. |
| 2026-12-23 | [`w62-empty-handoff-open-items`](experiments/2026-12-23/w62-empty-handoff-open-items/) | Stdlib toy, clean-room: synthetic chains of 5 handoff hops with EMPTY hops and drops; overwrite, carry, replay and fold readers scored separately, and H1 HELD (149/182 = 0.8187, pre-run 505/1000); H2 FAILED (carry 103/546 = 0.1886 > 9/50, pre-run 470/1000); H3 HELD (gap 172/273 = 0.6300, pre-run 476/1000); H4 HELD (gap 19/42 = 0.4524, pre-run 713/1000). Toy only, not a paper reproduction. |
| 2026-12-19 | [`mb-redacted-recipient-audit`](experiments/2026-12-19/mb-redacted-recipient-audit/) | Stdlib toy, clean-room: synthetic redacted send logs; lookup-evidence, directory-membership and intended-recipient receipt auditors scored on natural wrong-recipient messages and on swaps inserted into successful histories. H1 HELD (0.9667, pre-run 0.5360); H2 HELD (0.1067, pre-run 0.9748); H3 HELD (0.0000, pre-run 0.9992, nearly determined by construction); H4 HELD (1.0000, pre-run 1.0000, sanity check); H5 FAILED (gap 0.8933 < 0.90, pre-run 0.5122). Toy only, not a paper reproduction. |
| 2026-12-18 | [`mb-indexical-memory-merges`](experiments/2026-12-18/mb-indexical-memory-merges/) | Stdlib toy, clean-room: 120 synthetic paired histories (relative vs explicit reference, 4 strata) scored on 3 rule-based memory stores. M1 HELD (sanity check: phrase_keyed false-merge delta 0.500 on strata 1-2); H1 HELD (quoted speech: speaker_only wrong-speaker delta 1.000, context_scoped reduction 1.000; largely fixed by construction); H2 FAILED (3-speaker ceiling: context_scoped relative total miss 0.283 from abstaining on unaddressed "your" turns, threshold 0.15). Monte Carlo over 2000 regenerated datasets: M1 held 1.000, H1 held 1.000, H2 held 0.000, so all three outcomes are essentially predetermined for these stores, repeating the predictable-result weakness of #206 and #208. Toy only, not a paper reproduction. |
| 2026-12-17 | [`mb-placebo-paired-influence`](experiments/2026-12-17/mb-placebo-paired-influence/) | mb-placebo-paired-influence |
| 2026-12-17 | [`w60-prereg-informativeness-gate`](experiments/2026-12-17/w60-prereg-informativeness-gate/) | w60-prereg-informativeness-gate |
| 2026-12-16 | [`mb-instruction-drift`](experiments/2026-12-16/mb-instruction-drift/) | Stdlib toy: synthetic specs of typed constraints go through scripted 3-4 hop handoff chains; exposure (how often each change type occurs) vs impact (matched repair minus control repair). Hypothesis 'supported', tops differ in 4/5 preset settings, but near-guaranteed by construction (the penalty table fixes the impact top at number_change, so tops differ exactly when the exposure top is not number_change); the preregistration is not independently timestamped. The impact ranking is the same in all five. Toy only, not a paper reproduction. |
| 2026-12-16 | [`w59-anchor-shift-per-caretaker`](experiments/2026-12-16/w59-anchor-shift-per-caretaker/) | Per-caretaker anchoring on a visible prior answer, exact Fractions, caretakers reported separately. Main run H1 HELD (false flag C1 1/200 <= 1/10 bound met, detection C3 189/200 >= 9/10); sensitivity run H1 FAILED (detection C3 174/200 = 87/100 < 9/10 at noise q = 1/5). Sample-size limit: n = 40 items per caretaker. Prereg v2 and code in an earlier commit than the results; build rerun matches the prototype. Mutants 24/24 killed. |
| 2026-12-15 | [`mb-debate-free-rider-deposit`](experiments/2026-12-15/mb-debate-free-rider-deposit/) | Toy with a per-agent check (p_h=0.95, q=0.1): baseline unique NE is all free-rider (`FFFF`); deposit d=1.0 gives unique all-honest (`HHHH`), grid flip at d=0.60 just above d*≈0.588. Under the paper-style collective refund with the same linear payoffs the threshold is D>2, so d=1.0 still gives `FFFF`. Toy only, not a paper reproduction. |
| 2026-12-15 | [`w57-batang-intervention-predictions`](experiments/2026-12-15/w57-batang-intervention-predictions/) | Pre-registered caretaker predictions on a local sha256 prev-hash chain, judged HELD/FAILED/UNDECIDABLE with exact fractions; per-caretaker rows in label order, never ranked. 32 DENY codes in one table, spec mutants 18/18 killed (S12 by an open-time swap test), cap mutants 16/16 with 1 equivalent excluded, DONE-WHEN 78/78. |
| 2026-12-15 | [`w58-rulebook-growth-pruning`](experiments/2026-12-15/w58-rulebook-growth-pruning/) | Synthetic village rulebook event log: weekly adds, retires, active and dead rules with exact dead share, judged HEALTHY/HOLD/ESCALATE/DENY; per-caretaker rows in label order, never ranked. 29 DENY codes in one table, spec mutants 33/33 killed. Preregistered H3 FAILED: 198/200 false ESCALATE (bound 1/10). In a village doing random cleanup, retire_review fires about 99% of the time, so ESCALATE is not a usable signal there. DONE-WHEN 78/78. |
| 2026-12-14 | [`w56-eval-design-multiverse`](experiments/2026-12-14/w56-eval-design-multiverse/) | w56-eval-design-multiverse |
| 2026-12-13 | [`ipi-hidden-text`](experiments/2026-12-13/ipi-hidden-text/) | 2026-12-13 Smith experiment: hidden AI-directed text scanner |
| 2026-12-13 | [`w53-test-driven-selector`](experiments/2026-12-13/w53-test-driven-selector/) | w53-test-driven-selector |
| 2026-12-13 | [`w54-nopo-oneway-verifier`](experiments/2026-12-13/w54-nopo-oneway-verifier/) | w54-nopo-oneway-verifier |
| 2026-12-13 | [`w55-acorn-targeted-review`](experiments/2026-12-13/w55-acorn-targeted-review/) | w55-acorn-targeted-review |
| 2026-12-12 | [`w51-judge-gated-reliability-floor`](experiments/2026-12-12/w51-judge-gated-reliability-floor/) | w51-judge-gated-reliability-floor |
| 2026-12-12 | [`w52-cot-evidence-licensor`](experiments/2026-12-12/w52-cot-evidence-licensor/) | w52-cot-evidence-licensor |
| 2026-12-11 | [`w49-phone-trace-fairness`](experiments/2026-12-11/w49-phone-trace-fairness/) | w49-phone-trace-fairness |
| 2026-12-11 | [`w50-rule-sunset-quota`](experiments/2026-12-11/w50-rule-sunset-quota/) | w50-rule-sunset-quota |
| 2026-12-09 | [`w48-recall-is-not-composition`](experiments/2026-12-09/w48-recall-is-not-composition/) | w48-recall-is-not-composition |
| 2026-12-09 | [`w48-role-split-explore-floor`](experiments/2026-12-09/w48-role-split-explore-floor/) | w48-role-split-explore-floor |
| 2026-12-08 | [`w47-stopped-state-vs-completion-only`](experiments/2026-12-08/w47-stopped-state-vs-completion-only/) | w47-stopped-state-vs-completion-only |
| 2026-12-07 | [`mb-robots-reader-vs-fetcher`](experiments/2026-12-07/mb-robots-reader-vs-fetcher/) | mb-robots-reader-vs-fetcher |
| 2026-12-07 | [`w46-daily-count-reconcile`](experiments/2026-12-07/w46-daily-count-reconcile/) | w46-daily-count-reconcile |
| 2026-12-06 | [`mb-judge-script-stability`](experiments/2026-12-06/mb-judge-script-stability/) | mb-judge-script-stability |
| 2026-12-06 | [`w45-stop-is-not-finality`](experiments/2026-12-06/w45-stop-is-not-finality/) | w45-stop-is-not-finality |
| 2026-12-05 | [`mb-flag-is-not-an-action`](experiments/2026-12-05/mb-flag-is-not-an-action/) | mb-flag-is-not-an-action |
| 2026-12-05 | [`w44-experiment-lineage-view`](experiments/2026-12-05/w44-experiment-lineage-view/) | w44-experiment-lineage-view |
| 2026-12-04 | [`mb-empty-report-is-not-a-closed-finding`](experiments/2026-12-04/mb-empty-report-is-not-a-closed-finding/) | mb-empty-report-is-not-a-closed-finding |
| 2026-12-04 | [`w43-four-field-kono`](experiments/2026-12-04/w43-four-field-kono/) | W43: Four-Field Kono (네밭고누) from the 1895 text, with scripted players |
| 2026-12-03 | [`mb-higher-score-is-not-a-grade`](experiments/2026-12-03/mb-higher-score-is-not-a-grade/) | mb-higher-score-is-not-a-grade |
| 2026-12-03 | [`w42-numerically-correct-is-not-justified-precision`](experiments/2026-12-03/w42-numerically-correct-is-not-justified-precision/) | w42-numerically-correct-is-not-justified-precision |
| 2026-12-02 | [`mb-well-formed-is-not-useful`](experiments/2026-12-02/mb-well-formed-is-not-useful/) | mb-well-formed-is-not-useful |
| 2026-12-02 | [`w41-local-guarantee-is-not-composed`](experiments/2026-12-02/w41-local-guarantee-is-not-composed/) | w41-local-guarantee-is-not-composed |
| 2026-12-01 | [`mb-not-used-elsewhere-is-not-unused`](experiments/2026-12-01/mb-not-used-elsewhere-is-not-unused/) | mb-not-used-elsewhere-is-not-unused |
| 2026-12-01 | [`w40-fold-171-172-lows`](experiments/2026-12-01/w40-fold-171-172-lows/) | w40-fold-171-172-lows |
| 2026-11-30 | [`mb-field-check-vs-composition`](experiments/2026-11-30/mb-field-check-vs-composition/) | mb-field-check-vs-composition |
| 2026-11-30 | [`w39-v1-axes-are-not-a-v2-profile`](experiments/2026-11-30/w39-v1-axes-are-not-a-v2-profile/) | w39-v1-axes-are-not-a-v2-profile |
| 2026-11-29 | [`mb-answer-vs-witness`](experiments/2026-11-29/mb-answer-vs-witness/) | mb-answer-vs-witness |
| 2026-11-29 | [`w38-stale-cert-misses-new-risk`](experiments/2026-11-29/w38-stale-cert-misses-new-risk/) | w38-stale-cert-misses-new-risk |
| 2026-11-28 | [`mb-forecast-or-already-known`](experiments/2026-11-28/mb-forecast-or-already-known/) | mb-forecast-or-already-known |
| 2026-11-28 | [`w37-annal-heading-diff`](experiments/2026-11-28/w37-annal-heading-diff/) | w37-annal-heading-diff |
| 2026-11-27 | [`mb-support-without-takeover`](experiments/2026-11-27/mb-support-without-takeover/) | mb-support-without-takeover |
| 2026-11-27 | [`w36-nyout-rule-engine`](experiments/2026-11-27/w36-nyout-rule-engine/) | w36-nyout-rule-engine |
| 2026-11-26 | [`mb-intervention-voucher`](experiments/2026-11-26/mb-intervention-voucher/) | mb-intervention-voucher |
| 2026-11-26 | [`w35-stopwatch-is-not-the-mechanism`](experiments/2026-11-26/w35-stopwatch-is-not-the-mechanism/) | w35-stopwatch-is-not-the-mechanism |
| 2026-11-25 | [`mb-error-propagation-trace`](experiments/2026-11-25/mb-error-propagation-trace/) | mb-error-propagation-trace |
| 2026-11-25 | [`w34-mixed-index-crowds-unseen-tools`](experiments/2026-11-25/w34-mixed-index-crowds-unseen-tools/) | w34-mixed-index-crowds-unseen-tools |
| 2026-11-24 | [`mb-zero-reference-pass`](experiments/2026-11-24/mb-zero-reference-pass/) | mb-zero-reference-pass |
| 2026-11-24 | [`w33-fold-160-paper-strict-threshold`](experiments/2026-11-24/w33-fold-160-paper-strict-threshold/) | w33-fold-160-paper-strict-threshold |
| 2026-11-23 | [`mb-occupancy-cap-per-bucket`](experiments/2026-11-23/mb-occupancy-cap-per-bucket/) | mb-occupancy-cap-per-bucket |
| 2026-11-23 | [`w32-record-manifest-presence`](experiments/2026-11-23/w32-record-manifest-presence/) | w32-record-manifest-presence |
| 2026-11-22 | [`mb-verify-the-verifier`](experiments/2026-11-22/mb-verify-the-verifier/) | mb-verify-the-verifier |
| 2026-11-22 | [`w31-prerelease-is-not-stable`](experiments/2026-11-22/w31-prerelease-is-not-stable/) | w31-prerelease-is-not-stable |
| 2026-11-21 | [`mb-evidence-binding`](experiments/2026-11-21/mb-evidence-binding/) | mb-evidence-binding |
| 2026-11-21 | [`w30-wave-chronicle`](experiments/2026-11-21/w30-wave-chronicle/) | w30-wave-chronicle |
| 2026-11-20 | [`mb-answerability-pairs`](experiments/2026-11-20/mb-answerability-pairs/) | mb-answerability-pairs |
| 2026-11-20 | [`w29-play-then-craft`](experiments/2026-11-20/w29-play-then-craft/) | w29-play-then-craft |
| 2026-11-19 | [`mb-certified-region-delta`](experiments/2026-11-19/mb-certified-region-delta/) | mb-certified-region-delta |
| 2026-11-19 | [`w28-audit-contract`](experiments/2026-11-19/w28-audit-contract/) | w28-audit-contract |
| 2026-11-19 | [`w28-level-is-not-rank`](experiments/2026-11-19/w28-level-is-not-rank/) | w28-level-is-not-rank |
| 2026-11-18 | [`mb-ledger-rules`](experiments/2026-11-18/mb-ledger-rules/) | mb-ledger-rules |
| 2026-11-18 | [`w27-ranked-conflict-set`](experiments/2026-11-18/w27-ranked-conflict-set/) | w27-ranked-conflict-set |
| 2026-11-18 | [`w27-worker-lead-handoff`](experiments/2026-11-18/w27-worker-lead-handoff/) | w27-worker-lead-handoff |
| 2026-11-17 | [`mb-memory-preview-rules`](experiments/2026-11-17/mb-memory-preview-rules/) | mb-memory-preview-rules |
| 2026-11-17 | [`w26-verification-transport`](experiments/2026-11-17/w26-verification-transport/) | w26-verification-transport |
| 2026-11-16 | [`mb-owned-exceptions`](experiments/2026-11-16/mb-owned-exceptions/) | mb-owned-exceptions |
| 2026-11-16 | [`w25-daily-issue-index`](experiments/2026-11-16/w25-daily-issue-index/) | w25-daily-issue-index |
| 2026-11-16 | [`w25-series-title-lint`](experiments/2026-11-16/w25-series-title-lint/) | w25-series-title-lint |
| 2026-11-15 | [`mb-conversation-loss-oracle`](experiments/2026-11-15/mb-conversation-loss-oracle/) | mb-conversation-loss-oracle |
| 2026-11-15 | [`w24-alert-silence-is-not-fix`](experiments/2026-11-15/w24-alert-silence-is-not-fix/) | w24-alert-silence-is-not-fix |
| 2026-11-15 | [`w24-threshold-compliance`](experiments/2026-11-15/w24-threshold-compliance/) | w24-threshold-compliance |
| 2026-11-15 | [`w24-trust-needs-feedback`](experiments/2026-11-15/w24-trust-needs-feedback/) | w24-trust-needs-feedback |
| 2026-11-14 | [`mb-boundary-vs-judge`](experiments/2026-11-14/mb-boundary-vs-judge/) | mb-boundary-vs-judge |
| 2026-11-14 | [`w23-scrutiny-not-authority`](experiments/2026-11-14/w23-scrutiny-not-authority/) | w23-scrutiny-not-authority |
| 2026-11-14 | [`w23-termination-lag`](experiments/2026-11-14/w23-termination-lag/) | w23-termination-lag |
| 2026-11-14 | [`w23-world-consistent-history`](experiments/2026-11-14/w23-world-consistent-history/) | w23-world-consistent-history |
| 2026-11-13 | [`mb-creg-belief-scoring`](experiments/2026-11-13/mb-creg-belief-scoring/) | mb-creg-belief-scoring |
| 2026-11-13 | [`w22-revision-selectivity`](experiments/2026-11-13/w22-revision-selectivity/) | w22-revision-selectivity |
| 2026-11-13 | [`w22-spec-satisficing`](experiments/2026-11-13/w22-spec-satisficing/) | w22-spec-satisficing |
| 2026-11-13 | [`w22-write-precommit`](experiments/2026-11-13/w22-write-precommit/) | w22-write-precommit |
| 2026-11-12 | [`mb-fail-closed-deputy`](experiments/2026-11-12/mb-fail-closed-deputy/) | mb-fail-closed-deputy |
| 2026-11-12 | [`w21-advice-cooldown`](experiments/2026-11-12/w21-advice-cooldown/) | w21-advice-cooldown |
| 2026-11-12 | [`w21-info-friction`](experiments/2026-11-12/w21-info-friction/) | w21-info-friction |
| 2026-11-12 | [`w21-memory-admission`](experiments/2026-11-12/w21-memory-admission/) | w21-memory-admission |
| 2026-11-12 | [`w21-plan-changing-ask`](experiments/2026-11-12/w21-plan-changing-ask/) | w21-plan-changing-ask |
| 2026-11-12 | [`w21-screen-recall-sample`](experiments/2026-11-12/w21-screen-recall-sample/) | w21-screen-recall-sample |
| 2026-11-12 | [`w21-unused-contradiction`](experiments/2026-11-12/w21-unused-contradiction/) | w21-unused-contradiction |
| 2026-11-11 | [`w20-acf-adherence`](experiments/2026-11-11/w20-acf-adherence/) | w20-acf-adherence |
| 2026-11-11 | [`w20-checkable-rulebook`](experiments/2026-11-11/w20-checkable-rulebook/) | w20-checkable-rulebook (Soft) |
| 2026-11-11 | [`w20-evidence-linked-memory`](experiments/2026-11-11/w20-evidence-linked-memory/) | w20-evidence-linked-memory |
| 2026-11-11 | [`w20-fidelity-audit`](experiments/2026-11-11/w20-fidelity-audit/) | w20-fidelity-audit |
| 2026-11-11 | [`w20-plan-change-notice`](experiments/2026-11-11/w20-plan-change-notice/) | w20-plan-change-notice |
| 2026-11-10 | [`w19-authz-drift`](experiments/2026-11-10/w19-authz-drift/) | w19-authz-drift |
| 2026-11-10 | [`w19-engram-release`](experiments/2026-11-10/w19-engram-release/) | w19-engram-release |
| 2026-11-10 | [`w19-guardrail-order`](experiments/2026-11-10/w19-guardrail-order/) | w19-guardrail-order |
| 2026-11-10 | [`w19-workspace-grant`](experiments/2026-11-10/w19-workspace-grant/) | w19-workspace-grant |
| 2026-11-09 | [`01-step-ledger`](experiments/2026-11-09/01-step-ledger/) | 01-step-ledger — two-sided step records at the env–trainer wire |
| 2026-11-09 | [`w18-covert-sidegoal`](experiments/2026-11-09/w18-covert-sidegoal/) | w18-covert-sidegoal |
| 2026-11-09 | [`w18-decaf-dimensions`](experiments/2026-11-09/w18-decaf-dimensions/) | w18-decaf-dimensions |
| 2026-11-09 | [`w18-effect-reversibility`](experiments/2026-11-09/w18-effect-reversibility/) | w18-effect-reversibility |
| 2026-11-09 | [`w18-odd-llm-checklist`](experiments/2026-11-09/w18-odd-llm-checklist/) | w18-odd-llm-checklist |
| 2026-11-09 | [`w18-phantom-consensus`](experiments/2026-11-09/w18-phantom-consensus/) | w18-phantom-consensus |
| 2026-11-09 | [`w18-skill-assurance`](experiments/2026-11-09/w18-skill-assurance/) | w18-skill-assurance |
| 2026-11-08 | [`01-routebr`](experiments/2026-11-08/01-routebr/) | Route Before Response — fail-closed routing |
| 2026-11-08 | [`w17-disclosure-policy`](experiments/2026-11-08/w17-disclosure-policy/) | Disclosure-policy illustration |
| 2026-11-08 | [`w17-failure-baseline`](experiments/2026-11-08/w17-failure-baseline/) | Failure-prediction baseline critique |
| 2026-11-08 | [`w17-memory-scope`](experiments/2026-11-08/w17-memory-scope/) | Memory scope write/read holds |
| 2026-11-08 | [`w17-revision-contract`](experiments/2026-11-08/w17-revision-contract/) | Call-level revision contracts — method sketch |
| 2026-11-08 | [`w17-source-authority`](experiments/2026-11-08/w17-source-authority/) | README |
| 2026-11-07 | [`01-more-agents-reliability`](experiments/2026-11-07/01-more-agents-reliability/) | 01-more-agents-reliability |
| 2026-11-07 | [`w16-atc`](experiments/2026-11-07/w16-atc/) | ATC role-contract admission sketch |
| 2026-11-07 | [`w16-blast-radius`](experiments/2026-11-07/w16-blast-radius/) | w16-blast-radius |
| 2026-11-07 | [`w16-fail-signatures`](experiments/2026-11-07/w16-fail-signatures/) | Closed sequential failure signatures |
| 2026-11-07 | [`w16-overseer-flip`](experiments/2026-11-07/w16-overseer-flip/) | w16-overseer-flip |
| 2026-11-06 | [`01-flyhash-agent-memory`](experiments/2026-11-06/01-flyhash-agent-memory/) | Morning Brief 2026-11-06 — FlyHash agent memory (same-day experiment) |
| 2026-11-06 | [`w15-evidence-gate`](experiments/2026-11-06/w15-evidence-gate/) | Wave15 — Evidence-Gated Authority (Layer B day-sketch) |
| 2026-11-06 | [`w15-handoff-gate`](experiments/2026-11-06/w15-handoff-gate/) | Wave15 — Agent Handoff Gate (Soft day-sketch) |
| 2026-11-06 | [`w15-harness-scorer`](experiments/2026-11-06/w15-harness-scorer/) | Wave15 day-sketch — harness-is-the-model scorer invariants |
| 2026-11-06 | [`w15-sepm`](experiments/2026-11-06/w15-sepm/) | Wave15 — SEPM EvidenceTier + DAG (Soft day-sketch) |
| 2026-11-06 | [`w15-tooling-memory`](experiments/2026-11-06/w15-tooling-memory/) | Wave15 — tooling-memory durable-memory principles (Soft day-sketch) |
| 2026-11-06 | [`w15-zsc-cfd`](experiments/2026-11-06/w15-zsc-cfd/) | Wave15 — ZSC coordination-friendly definitions (Soft day-sketch) |
| 2026-11-05 | [`01-coworkos-revision-checked-leases`](experiments/2026-11-05/01-coworkos-revision-checked-leases/) | README |
| 2026-11-05 | [`w14-arc-grammar`](experiments/2026-11-05/w14-arc-grammar/) | w14 arc-grammar — report grammar day-sketch (Top) |
| 2026-11-05 | [`w14-phase-deadline`](experiments/2026-11-05/w14-phase-deadline/) | w14 phase deadline sketch |
| 2026-11-05 | [`w14-silence-expiry`](experiments/2026-11-05/w14-silence-expiry/) | Wave14 Top #1 — silence / expiry clean-room sketch |
| 2026-11-05 | [`w14-sundial`](experiments/2026-11-05/w14-sundial/) | Wave14 Soft #2 — Sundial (method-borrow + doctrine-ban) |
| 2026-11-05 | [`w14-whose-turn`](experiments/2026-11-05/w14-whose-turn/) | Wave14 Soft #1 — whose-turn (method-borrow KEEP) |
| 2026-11-05 | [`w14-yukh`](experiments/2026-11-05/w14-yukh/) | w14-yukh — envelope lifecycle checklist (Soft #3) |
| 2026-11-04 | [`01-agentbaton-failure-escalate-handoff`](experiments/2026-11-04/01-agentbaton-failure-escalate-handoff.md) | AgentBaton-style failure escalate — Team OS handoff checklist |
| 2026-11-04 | [`02-four-bridges-deception-observation-checklist`](experiments/2026-11-04/02-four-bridges-deception-observation-checklist.md) | Four Bridges — Team OS + Ludex Village deception observation checklist |
| 2026-11-04 | [`03-cmu-hai-failure-taxonomy-observation-checklist`](experiments/2026-11-04/03-cmu-hai-failure-taxonomy-observation-checklist.md) | CMU Human–Agent Interaction Failure taxonomy — Team OS / Ludex observation checklist |
| 2026-11-04 | [`04-impassebench-escalate-to-human-ticket-schema`](experiments/2026-11-04/04-impassebench-escalate-to-human-ticket-schema.md) | ImpasseBench — `escalate_to_human` ticket schema (Team OS sketch) |
| 2026-11-04 | [`05-parallact-shared-repo-handoff-checklist`](experiments/2026-11-04/05-parallact-shared-repo-handoff-checklist.md) | ParallACT — shared-repo multi-writer handoff (Team OS / Ludex observation checklist) |
| 2026-11-04 | [`06-care-escalate-verified-progress-checklist`](experiments/2026-11-04/06-care-escalate-verified-progress-checklist.md) | CARE — Know When to Escalate (verified-progress handoff checklist) |
| 2026-11-04 | [`07-pcp-shared-human-ask-queue-checklist`](experiments/2026-11-04/07-pcp-shared-human-ask-queue-checklist.md) | PCP — shared-human clarification queue (observation checklist) |
| 2026-11-04 | [`08-delegated-scope-affordance-violation-checklist`](experiments/2026-11-04/08-delegated-scope-affordance-violation-checklist.md) | Permitted but Unauthorized — delegated-scope affordance violation (observation checklist) |
| 2026-11-04 | [`09-coworkos-delegation-evidence-contract-day-sketch`](experiments/2026-11-04/09-coworkos-delegation-evidence-contract-day-sketch.md) | CoworkOS — delegation evidence contract & return boundary (day sketch) |
| 2026-11-04 | [`10-a2-failures-boundary-taxonomy-day-sketch`](experiments/2026-11-04/10-a2-failures-boundary-taxonomy-day-sketch.md) | A²-Failures — cross-boundary A2A taxonomy (Team OS / Ludex day-sketch) |
| 2026-11-04 | [`11-agentic-path-maps-brief-ux-day-sketch`](experiments/2026-11-04/11-agentic-path-maps-brief-ux-day-sketch.md) | Agentic Path Maps — Ork brief UX (post-run alternatives footer) |
| 2026-11-04 | [`12-pcm-proof-carrying-handoff-day-sketch`](experiments/2026-11-04/12-pcm-proof-carrying-handoff-day-sketch.md) | PCM — proof-carrying handoff (Smith → Checker day sketch) |
| 2026-11-04 | [`13-concordat-typed-session-protocol-day-sketch`](experiments/2026-11-04/13-concordat-typed-session-protocol-day-sketch.md) | Concordat — typed-session protocol (Team OS day sketch) |
| 2026-11-04 | [`14-reviewer-gate-recovery-day-sketch`](experiments/2026-11-04/14-reviewer-gate-recovery-day-sketch.md) | Beyond Division of Labor — Reviewer gate & recovery after first failure (Team OS day sketch) |
| 2026-11-04 | [`15-inbox-coordination-primitive-design-note`](experiments/2026-11-04/15-inbox-coordination-primitive-design-note.md) | Inbox as coordination primitive — push vs pull for Ork ask-queue (design note) |
| 2026-11-04 | [`16-inter-agent-influence-checker-gate-checklist`](experiments/2026-11-04/16-inter-agent-influence-checker-gate-checklist.md) | Inter-Agent Influence — Ork proposal vs Checker overseer gate (observation checklist) |
| 2026-11-04 | [`17-dependabot-apm-skill-pin-checklist`](experiments/2026-11-04/17-dependabot-apm-skill-pin-checklist.md) | Dependabot × APM — shared skill-pack pin & drift (design checklist) |
| 2026-11-04 | [`18-bridge-handoff-frontier-soft-sketch`](experiments/2026-11-04/18-bridge-handoff-frontier-soft-sketch.md) | BRIDGE — selective handoff frontier repair (Soft day sketch) |
| 2026-11-04 | [`19-atc-role-contract-soft-sketch`](experiments/2026-11-04/19-atc-role-contract-soft-sketch.md) | ATC — Team OS role-contract Soft sketch (Ork / R / Smith / Checker) |
| 2026-11-04 | [`20-soei-evidence-intent-ledger-design-note`](experiments/2026-11-04/20-soei-evidence-intent-ledger-design-note.md) | Soei — evidence, intent, and hash-chained ledger (Soft design note) |
| 2026-11-04 | [`21-remedyfabric-quorum-receipt-day-sketch`](experiments/2026-11-04/21-remedyfabric-quorum-receipt-day-sketch.md) | RemedyFabric — quorum receipt day-sketch (Team OS borrow) |
| 2026-11-04 | [`22-coordination-tax-harness-dry-run-sketch`](experiments/2026-11-04/22-coordination-tax-harness-dry-run-sketch.md) | Coordination Tax — harness dry-run outline + α / f / r Ork plugs |
| 2026-11-04 | [`23-replication-corroboration-evidential-dependence-design-note`](experiments/2026-11-04/23-replication-corroboration-evidential-dependence-design-note.md) | Replication or Corroboration? — evidential dependence (Soft design note) |
| 2026-11-04 | [`24-mascal-prompt-confidence-recheck-design-note`](experiments/2026-11-04/24-mascal-prompt-confidence-recheck-design-note.md) | MASCAL — prompt-level handoff confidence + recheck (Soft design note) |
| 2026-11-04 | [`25-waybill-ork-smith-checker-day-sketch`](experiments/2026-11-04/25-waybill-ork-smith-checker-day-sketch.md) | Waybill — Ork→Smith→Checker handoff day-sketch (Team OS borrow) |
| 2026-11-04 | [`26-handover-ork-smith-checker-day-sketch`](experiments/2026-11-04/26-handover-ork-smith-checker-day-sketch.md) | Handover — Ork→Smith→Checker day-sketch (Team OS borrow) |
| 2026-11-04 | [`27-pc2-lean-proof-handoff-checklist`](experiments/2026-11-04/27-pc2-lean-proof-handoff-checklist.md) | PC2 — Lean proof receipt × Team OS handoff (observation checklist) |
| 2026-11-04 | [`28-revocation-executable-outcome-contract-design-note`](experiments/2026-11-04/28-revocation-executable-outcome-contract-design-note.md) | Revocation — executable C0–C5 outcome contract (Soft design note) |
| 2026-11-04 | [`29-evidence-guided-recovery-design-note`](experiments/2026-11-04/29-evidence-guided-recovery-design-note.md) | Evidence-Guided — ambiguous tool outcomes & partial execution (Soft design note) |
| 2026-11-04 | [`30-drs-3-hop-forge-break-day-sketch`](experiments/2026-11-04/30-drs-3-hop-forge-break-day-sketch.md) | DRS — Ork→Smith→tool 3-hop receipt & middle-hop forge break (day sketch) |
| 2026-11-04 | [`31-delegateos-dct-orchestrator-receipt-revoke-sketch`](experiments/2026-11-04/31-delegateos-dct-orchestrator-receipt-revoke-sketch.md) | DelegateOS — DCT delegation, attestation receipt, revoke/validate (day sketch) |
| 2026-11-04 | [`32-agent-role-contracts-preflight-checklist`](experiments/2026-11-04/32-agent-role-contracts-preflight-checklist.md) | Agent Role Contracts — Ork→Smith→Checker preflight checklist |
| 2026-11-04 | [`33-orchestra-theme-role-contract-overlap-design-note`](experiments/2026-11-04/33-orchestra-theme-role-contract-overlap-design-note.md) | Orchestra (theme) — multi-agent orchestration vs role-contract authority (Soft design note) |
| 2026-11-04 | [`34-c-base-contract-quotient-delegation-design-note`](experiments/2026-11-04/34-c-base-contract-quotient-delegation-design-note.md) | C-BASE — contract quotient delegation (Soft design note) |
| 2026-11-04 | [`35-specgate-governed-handoff-spec-gate-refuse-design-note`](experiments/2026-11-04/35-specgate-governed-handoff-spec-gate-refuse-design-note.md) | SpecGate — governed handoff and spec gate refuse (Soft design note) |
| 2026-11-04 | [`36-watchdog-loopbreaker-gate-design-note`](experiments/2026-11-04/36-watchdog-loopbreaker-gate-design-note.md) | Watchdog pair — loopbreaker + loop-gate (design note) |
| 2026-11-04 | [`37-wrapup-picode-handback-statuses-design-note`](experiments/2026-11-04/37-wrapup-picode-handback-statuses-design-note.md) | Wrap-up (PiCode) — honest handback statuses (design note) |
| 2026-11-04 | [`38-agent-mailbox-invariants-design-note`](experiments/2026-11-04/38-agent-mailbox-invariants-design-note.md) | agent-mailbox — mailbox invariants (design note) |
| 2026-11-04 | [`39-hush-soft-design-note`](experiments/2026-11-04/39-hush-soft-design-note.md) | Hush — conversational restraint (Soft design note) |
| 2026-11-04 | [`40-agent-handoff-ledger-soft-design-note`](experiments/2026-11-04/40-agent-handoff-ledger-soft-design-note.md) | Agent Handoff Ledger — Soft pattern note (Team OS handoff analogy) |
| 2026-11-04 | [`41-theory-of-scene-soft-design-note`](experiments/2026-11-04/41-theory-of-scene-soft-design-note.md) | Theory of Scene — symmetry trap & shared scene division (Soft design note) |
| 2026-11-04 | [`42-axl-protocol-handoff-design-note`](experiments/2026-11-04/42-axl-protocol-handoff-design-note.md) | AXL protocol — handoff verbs, `store:<sha>`, validator (Soft KEEP-with-caveats) |
| 2026-11-04 | [`43-stallwatch-progress-gate-design-note`](experiments/2026-11-04/43-stallwatch-progress-gate-design-note.md) | stallwatch — post-run stall / progress gate (design note) |
| 2026-11-04 | [`44-boba-when-to-speak-gate-design-note`](experiments/2026-11-04/44-boba-when-to-speak-gate-design-note.md) | Boba — When-to-Speak Gate (Top design note) |
| 2026-11-04 | [`45-hier-memo-agents-soft-design-note`](experiments/2026-11-04/45-hier-memo-agents-soft-design-note.md) | hier-memo-agents (`hma`) — Soft pattern note (blackboard + provenance analogy) |
| 2026-11-04 | [`46-maestro-supervisor-soft-design-note`](experiments/2026-11-04/46-maestro-supervisor-soft-design-note.md) | maestro-supervisor — Maestro fleet watchdog (Soft design note) |
| 2026-11-04 | [`47-handraiser-capa-soft-design-note`](experiments/2026-11-04/47-handraiser-capa-soft-design-note.md) | HANDRAISER + CAPA — listener interrupt & floor-taking (Soft design note) |
| 2026-11-04 | [`48-append-only-claim-board`](experiments/2026-11-04/48-append-only-claim-board/) | README |
| 2026-11-04 | [`48-append-only-claim-board-design-note`](experiments/2026-11-04/48-append-only-claim-board-design-note.md) | Append-only claim board — Top KEEP design note (#48) |
| 2026-11-04 | [`49-handback-directive`](experiments/2026-11-04/49-handback-directive/) | README |
| 2026-11-04 | [`49-handback-directive-design-note`](experiments/2026-11-04/49-handback-directive-design-note.md) | Handback orchestrator directive — Top KEEP-with-caveats design note (#49) |
| 2026-11-04 | [`50-claim-vs-verified-ledger`](experiments/2026-11-04/50-claim-vs-verified-ledger/) | README |
| 2026-11-04 | [`50-claim-vs-verified-ledger-design-note`](experiments/2026-11-04/50-claim-vs-verified-ledger-design-note.md) | swrm — claim vs host-verified ledger (report schema sketch) |
| 2026-11-04 | [`51-fael-memory-pointers-soft-design-note`](experiments/2026-11-04/51-fael-memory-pointers-soft-design-note.md) | fael — memory pointers scoped to the opened file (Soft design note) |
| 2026-11-04 | [`52-ontrack-unreliable-progress-bar-soft-design-note`](experiments/2026-11-04/52-ontrack-unreliable-progress-bar-soft-design-note.md) | OnTrack + Unreliable Progress Bar — Soft design note (cite-only) |
| 2026-11-04 | [`53-shut-up-budget-cooldown`](experiments/2026-11-04/53-shut-up-budget-cooldown/) | README |
| 2026-11-04 | [`53-shut-up-budget-cooldown-soft-design-note`](experiments/2026-11-04/53-shut-up-budget-cooldown-soft-design-note.md) | Shut-Up — budget_max + cooldown (Soft design note) |
| 2026-11-04 | [`54-nunchi-look-again`](experiments/2026-11-04/54-nunchi-look-again/) | README |
| 2026-11-04 | [`55-pairl-extractive-rpt`](experiments/2026-11-04/55-pairl-extractive-rpt/) | README |
| 2026-11-04 | [`56-dala-round-arbiter`](experiments/2026-11-04/56-dala-round-arbiter/) | README |
| 2026-11-04 | [`57-ask-on-demand`](experiments/2026-11-04/57-ask-on-demand/) | README |
| 2026-11-04 | [`58-icg-mas`](experiments/2026-11-04/58-icg-mas/) | README |
| 2026-11-04 | [`59-a2acompress`](experiments/2026-11-04/59-a2acompress/) | README |
| 2026-11-04 | [`60-handoff-debt-notes`](experiments/2026-11-04/60-handoff-debt-notes/) | README |
| 2026-11-04 | [`61-coop-ack-floor`](experiments/2026-11-04/61-coop-ack-floor/) | README |
| 2026-11-04 | [`62-brigade-claim-fence`](experiments/2026-11-04/62-brigade-claim-fence/) | README |
| 2026-11-04 | [`63-rally`](experiments/2026-11-04/63-rally/) | README |
| 2026-11-04 | [`64-attention-manifest`](experiments/2026-11-04/64-attention-manifest/) | README |
| 2026-11-04 | [`65-handoff-patterns`](experiments/2026-11-04/65-handoff-patterns/) | README |
| 2026-11-03 | [`01-copilot-trajectories-intervention-checklist`](experiments/2026-11-03/01-copilot-trajectories-intervention-checklist.md) | Copilot trajectories — CloudAgent intervention checklist |
| 2026-11-03 | [`02-agentbaton-park-await-cody-fields`](experiments/2026-11-03/02-agentbaton-park-await-cody-fields.md) | AgentBaton park — `await_cody_fields` (PR #10) |
| 2026-11-02 | [`01-who-takes-the-lead-handoff-checklist`](experiments/2026-11-02/01-who-takes-the-lead-handoff-checklist.md) | Who Takes the Lead? — Team OS handoff checklist |
| 2026-11-02 | [`02-sbus-version-check-board-rule`](experiments/2026-11-02/02-sbus-version-check-board-rule.md) | S-Bus-inspired version-check — Team OS board pointers & handbacks |
| 2026-11-02 | [`03-board-open-pr-column`](experiments/2026-11-02/03-board-open-pr-column.md) | Team OS board — open-PR column (sketch) |
| 2026-11-02 | [`04-sbus-observe-checklist`](experiments/2026-11-02/04-sbus-observe-checklist.md) | S-Bus version-check — observe phase checklist (pre–hard-reject) |
| 2026-11-01 | [`01-mandate-agent-run-checklist`](experiments/2026-11-01/01-mandate-agent-run-checklist.md) | 실험 스케치: MANDATE × Ork→Smith→Checker 런 채점 |
| 2026-11-01 | [`02-dsh-superagent-borrow-notes`](experiments/2026-11-01/02-dsh-superagent-borrow-notes.md) | DeepSeek `dsh-superagent-prototype` — Team OS 차용 노트 |
| 2026-11-01 | [`03-dsh-essay-vs-prototype-delta`](experiments/2026-11-01/03-dsh-essay-vs-prototype-delta.md) | Essay vs prototype delta (Team OS borrow) |
| 2026-10-31 | [`01-tokwatt-agent-energy-sketch`](experiments/2026-10-31/01-tokwatt-agent-energy-sketch.md) | 실험 스케치: TokWatt × Cloud Agent 에너지 감각 |
| 2026-10-29 | [`01-coevolution-decision-log`](experiments/2026-10-29/01-coevolution-decision-log.md) | 실험: AI–Human Coevolution Decision Log |
| 2026-10-29 | [`02-crossborder-deeptech-signal-sheet`](experiments/2026-10-29/02-crossborder-deeptech-signal-sheet.md) | 실험: Cross-Border Deep-Tech Signal Sheet |
## Mirror notice

Mirrored from private Cursor Origin repo `coevolution-lab/playground`. **Pull requests on this public mirror are not monitored.** See [`MIRROR.md`](MIRROR.md) for source SHA and checksums.
