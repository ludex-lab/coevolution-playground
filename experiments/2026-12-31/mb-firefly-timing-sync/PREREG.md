# PREREG: mb-firefly-timing-sync

Clean-room stdlib toy, idea only from arXiv 2612.46851, "The Firefly Effect: Emergent Temporal Synchronization of Multi-Agent LLMs" (https://arxiv.org/abs/2612.46851). The toy uses hand-written rules and does not reproduce the paper's results. The paper's code repository has no licence and was not read or copied. Zero model calls.

## Question

When copying and a shared preference produce about the same concentration of choices, can an observer who sees only the choices tell the two apart with one statistic?

## Setup

- 12 agents, 8 slots numbered 0-7, 30 rounds numbered 1-30.
- Each agent has a fixed personal slot, drawn independently and uniformly from 0-7. The initial state, with every agent at its personal slot, is round 0. Round 0 is not recorded.
- Modal slot of a round: the slot chosen by the most agents; ties go to the lowest slot number.
- Independent rule: the agent picks its personal slot with probability 11/20; otherwise it picks a uniform slot from all 8 slots, so the fallback includes the personal slot.
- coupling: with probability 7/20 the agent copies the previous round's modal slot; otherwise it follows the independent rule. In round 1, the previous modal slot is the modal slot of the round-0 personal slots.
- shared: with probability 39/100 the agent picks slot 0 without observing others; otherwise it follows the independent rule.
- The shared slot is 0 and modal ties go to the lowest slot, as in the development pack, so the frozen calibration still applies. This slightly favours the shared slot.
- Both arms share the personal slots and also the common random draws. For each seed, the generator first draws the 12 personal slots, then for each (round, agent) in round-major, agent-minor order draws three integers: an arm-rule draw uniform on 0-1999, an independent-rule draw uniform on 0-19, and a fallback slot uniform on 0-7. coupling copies when the arm-rule draw is below 700 (700/2000 = 7/20). shared picks slot 0 when the arm-rule draw is below 780 (780/2000 = 39/100). The independent rule picks the personal slot when its draw is below 11 (11/20). All comparisons are exact integer comparisons. The generator is Python's random.Random seeded with the seed integer.

## Statistic and label

- A = the most-used slot over all 120 choices in rounds 11-20; ties go to the lowest slot number.
- S = the fraction of rounds 21-30 whose modal slot equals A.
- Label coupling if S < 3/4, otherwise shared.
- S is a multiple of 1/10, so S = 3/4 is impossible on any trace. The decision rule is still defined on any Fraction: it labels shared at exactly 3/4 and coupling just below 3/4. Unit tests check the rule at exactly 3/4 and just below, and check hand-made traces with S = 7/10 (coupling) and S = 8/10 (shared).
- The classifier takes only the trace of observed choices. It never receives the arm label or the seed.

## Concentration

Mean share of agents in the most-used slot of the round, over rounds 21-30. The paired difference is coupling minus shared, averaged over seeds. Concentration is a matching check only.

## Reference classifiers (not hypotheses)

- Chance: 1/2.
- Concentration-only: feature = the trace's concentration as defined above.
- Adjacent-round modal persistence: feature = the share of the 19 adjacent pairs (11,12), (12,13), ..., (29,30) whose modal slots are equal.
- Fitting uses the pooled calibration traces only (40 batches of 80 seeds, both arms, 6400 traces). Candidate thresholds are the distinct observed feature values. Directions are "shared if x >= t" or "shared if x < t". The fit maximizes the number of correct labels; ties go to the lowest threshold, then to the >= direction.
- Frozen values:
  - Concentration-only: shared if concentration < 19/40; otherwise coupling. In-sample correct: 3355 of 6400.
  - Persistence: shared if persistence < 18/19; otherwise coupling. In-sample correct: 3802 of 6400.
- A unit test refits both references on the calibration traces and checks that it reproduces these frozen values.
- The fitted persistence direction labels high persistence as coupling, and its in-sample accuracy of 3802/6400 (about 0.59) is below the 0.6625 development figure in the pack, whose fitting details were not given; nothing was tuned.

## Seeds

- Each seed is an integer derived from a fixed label: the first 8 bytes of the SHA-256 digest of the ASCII label, big-endian, modulo 2^62, plus 10^9 + 1. Every seed is above 10^9, so none can equal R's small seeds, including 1000-1079 and 2000-2079.
- Labels use the prefix "mb-firefly-timing-sync/2026-12-31/".
- Locked: "locked/i" for i = 0..79 (80 seeds).
- Calibration: "calibration/b/i" for b = 0..39 and i = 0..79 (40 batches of 80 seeds).
- Audit: "audit/b/i" for b = 0..39 and i = 0..79 (40 batches of 80 seeds).
- Test seeds, used by unit tests only: "test/i" for i = 0..79.
- All groups are disjoint; a unit test checks this.
- The locked seeds are run once, after commit 1. No parameter, statistic, or threshold changes after that.

## Prior rates before the locked run

A batch meets the H1 bar when its accuracy is at least 3/4 (120 of 160 traces).

- Prior HELD rate on calibration batches: 5 of 40 (1/8); mean batch accuracy 1143/1600; pooled accuracy 1143/1600 (4572 of 6400 traces); concentration-reference accuracy (in-sample) 671/1280; persistence-reference accuracy (in-sample) 1901/3200; caveat: this holds only for these two hand-written rules at matched concentration and does not show how to tell copying from shared preference in real agents.
- Prior HELD rate on audit batches: 4 of 40 (1/10); mean batch accuracy 283/400; pooled accuracy 283/400 (4528 of 6400 traces); concentration-reference accuracy 333/640; persistence-reference accuracy 3903/6400; caveat: this holds only for these two hand-written rules at matched concentration and does not show how to tell copying from shared preference in real agents.
- Calibration mean concentration: coupling 60941/128000, shared 12067/25600; paired difference (coupling minus shared) 303/64000.
- Audit mean concentration: coupling 60929/128000, shared 181171/384000; paired difference (coupling minus shared) 101/24000.
- The audit pooled accuracy 283/400 = 0.7075 is close to R's development accuracy 0.7313 (difference about 0.024, within one SE of 0.0294). Audit concentrations are about 0.476 and 0.472, close to R's 0.4669 and 0.4675. No parameter was tuned.

## H1

On the 80 locked seeds, one trace per arm per seed (160 traces), the statistic labels at least 3/4 of traces correctly (at least 120 of 160). Anything lower is FAILED. References and controls are not hypotheses.

Wherever the H1 outcome appears, the concentration-reference accuracy and the persistence-reference accuracy appear beside it. Caveat: this holds only for these two hand-written rules at matched concentration and does not show how to tell copying from shared preference in real agents.

## Disclosures

- Earlier hypotheses were replaced after exploration.
- The statistic was chosen from six tried.
- The shared-preference probability 0.39 and the 3/4 cutoff were fitted on calibration seeds.
- R's development accuracy was 0.7313 (SE 0.0294).
- This is a replication on fresh seeds rather than an independent test.
- Calibration reference accuracies are in-sample.

## Commit discipline

- Commit 1: this file, firefly_sim.py, run_experiment.py, test_experiment.py, commit_order_check.py. Commit 1 is pushed before any run on the locked seeds.
- Commit 2: results.json, RESULTS.md, calibration.json, audit.json, README.md, the checksum file SHA256SUMS, and the day README experiments/2026-12-31/README.md. The generators for all commit-2 content are in commit-1 code.
- SHA256SUMS covers exactly the other files in this folder. The day README is shared and is not listed in SHA256SUMS.
- commit_order_check.py uses no git, pins the digest of this file, exits 3 in the commit-1 state, and exits 0 in the commit-2 state only when the generated files match a rerun, SHA256SUMS is exact, and the day README has this experiment's row exactly once, no conflict markers, and the footer once on the last line.
