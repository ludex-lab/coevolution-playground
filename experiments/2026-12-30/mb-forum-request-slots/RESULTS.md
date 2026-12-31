# RESULTS: mb-forum-request-slots

Locked evaluation: 100 seeds, 8 agents per seed, 800 agents in total.
Metric: agents holding all 4 needed facts after round 16.

| arm | complete agents | total agents | fraction |
|---|---|---|---|
| request | 445 | 800 | 89/160 |
| random | 293 | 800 | 293/800 |
| no-repeat | 479 | 800 | 479/800 |
| random-2 | 152 | 800 | 19/100 |
| random-copy | 293 | 800 | 293/800 |

- request - random = 19/100
- request - no-repeat = -17/400
- request - random-2 = 293/800

H1 outcome: FAILED. Rule: request - random >= 1/5. Observed request - random = 19/100. Beside it: request - no-repeat = -17/400. Caveat: beating random broadcast does not show that requests themselves add value.

no-repeat, random-2 and random-copy are controls, not hypotheses.

## Prior rates recorded before the locked run

Calibration prior HELD rate: 23/40 (23 of 40 batches); mean request - random = 3307/16000; mean request - no-repeat = -633/16000; beating random broadcast does not show that requests themselves add value.

Audit prior HELD rate: 21/40 (21 of 40 batches); mean request - random = 41/200; mean request - no-repeat = -1211/32000; beating random broadcast does not show that requests themselves add value.

## Sanity checks (separate from the hypothesis)

- Deterministic replay from the same seed: 500 traced runs compared, 0 mismatches. ok=True
- Second copy of random with identical seeds: random-copy - random = 0/1. ok=True
- Slot capacity: 8000 rounds observed, max slots in a round = 3, rounds over 3 slots = 0, max fact posts in a request round = 2, request rounds over 2 fact posts = 0. ok=True
- No agent loses a fact: violations = 0, checked on per-round knowledge snapshots and posted facts. ok=True
- All arms start from identical facts, needs and listening draws: mismatches = 0. ok=True

Disclosure: the parameters and the 1/5 threshold were chosen after exploratory runs, so this is a replication on fresh seeds rather than an independent test.

Implementation complete, not self-verified.
