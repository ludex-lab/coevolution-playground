# mb-forum-request-slots

Clean-room stdlib toy loosely inspired by [arXiv 2612.45269](https://arxiv.org/abs/2612.45269), Decorum: Rule Evolution in Multi-Agent Forums. Idea only. The paper's repository has no licence and its code was not read or copied. This toy tests one fixed hand-written rule; it does not evolve rules and does not reproduce the paper's results. Zero model calls.

## Question

With three message slots per round, does reserving one slot for a request raise the share of agents that hold all four facts they need, compared with random broadcast, and how does that compare with a simpler no-repeat rule that uses no requests?

## Result

| arm | complete agents | fraction |
|---|---|---|
| request | 445/800 | 89/160 |
| random | 293/800 | 293/800 |
| no-repeat | 479/800 | 479/800 |
| random-2 | 152/800 | 19/100 |
| random-copy | 293/800 | 293/800 |

- request - random = 19/100
- request - no-repeat = -17/400
- request - random-2 = 293/800

H1 outcome: FAILED (request - random = 19/100, bar 1/5). Beside it: request - no-repeat = -17/400. Caveat: beating random broadcast does not show that requests themselves add value.

Calibration prior HELD rate: 23/40 (23 of 40 batches); mean request - random = 3307/16000; mean request - no-repeat = -633/16000; beating random broadcast does not show that requests themselves add value.

Audit prior HELD rate: 21/40 (21 of 40 batches); mean request - random = 41/200; mean request - no-repeat = -1211/32000; beating random broadcast does not show that requests themselves add value.

## Disclosures

- The parameters and the 1/5 threshold were chosen after exploratory runs, so this is a replication on fresh seeds rather than an independent test.
- This toy tests one fixed hand-written rule; it does not evolve rules and does not reproduce the paper's results.
- Controls (no-repeat, random-2, and a second copy of random) are reported separately and are not hypotheses.
- Details fixed before the run are in PREREG.md. Sanity checks are listed in RESULTS.md.

## Reproduce

    python3 -I -B run.py --out NEW_EMPTY_FOLDER
    python3 -I -B -m unittest
    python3 -I -B commit_order_check.py

Implementation complete, not self-verified.
